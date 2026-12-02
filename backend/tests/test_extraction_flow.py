"""Lecture par IA de bout en bout : email reçu -> tâche de fond -> fiche
chiffrée en base -> visible dans l'app. Le modèle est un faux."""

from datetime import timedelta

from httpx import AsyncClient
from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from recup.config import Settings
from recup.db.session import make_engine, make_sessionmaker
from recup.email.sender import MemoryEmailSender
from recup.extraction.models import Extraction
from recup.extraction.service import MAX_ATTEMPTS, extract_pending
from recup.extraction.tasks import make_extractor
from recup.inbound.models import InboundEmail
from tests.test_extraction_units import FakeExtractor
from tests.test_inbound_flow import _ingest, _manual_forward, _setup

# Ce que le faux modèle « lit » dans FORWARDED_SNCF_BODY (tests/emails.py) :
# Paris et Lyon sont dans l'email, le numéro de train 6611 est inventé.
ANSWER = {
    "booking_reference": None,
    "total_price": None,
    "segments": [
        {
            "carrier": None,
            "train_number": "6611",
            "origin": "Paris",
            "destination": "Lyon",
            "departure": None,
            "arrival": None,
        }
    ],
}


async def _run(settings: Settings, extractor: FakeExtractor) -> dict[str, int]:
    engine = make_engine(settings)
    try:
        return await extract_pending(make_sessionmaker(engine), settings, extractor)
    finally:
        await engine.dispose()


async def test_email_is_read_stored_encrypted_and_shown(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    headers, address = await _setup(client, outbox)
    await _ingest(db, settings, _manual_forward(address))
    fake = FakeExtractor(ANSWER)

    assert await _run(settings, fake) == {"extrait": 1}
    assert len(fake.messages) == 1
    assert "jean@example.com" not in fake.messages[0]  # masqué avant lecture

    extraction = await db.scalar(select(Extraction))
    assert extraction is not None
    assert (extraction.status, extraction.kind, extraction.extractor) == ("extrait", "train", "faux:test")
    assert extraction.dropped_count == 1  # le 6611 inventé
    assert extraction.fields is not None and b"Lyon" not in extraction.fields  # chiffré

    email = (await client.get("/v1/me/inbox", headers=headers)).json()["emails"][0]
    assert email["extraction"]["status"] == "extrait"
    segment = email["extraction"]["fields"]["segments"][0]
    assert (segment["origin"], segment["destination"], segment["train_number"]) == ("Paris", "Lyon", None)

    # Déjà lu : rien à refaire au passage suivant.
    assert await _run(settings, fake) == {}
    assert len(fake.messages) == 1


async def test_failure_is_retried_later_then_abandoned(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    headers, address = await _setup(client, outbox)
    await _ingest(db, settings, _manual_forward(address))
    down = FakeExtractor(error="injoignable")

    for attempt in range(1, MAX_ATTEMPTS + 1):
        assert await _run(settings, down) == {"echec": 1}
        # Pas de nouvel essai tout de suite...
        assert await _run(settings, down) == {}
        # ... mais 10 minutes plus tard, oui (jusqu'à MAX_ATTEMPTS).
        await db.execute(update(Extraction).values(updated_at=Extraction.updated_at - timedelta(minutes=11)))
        await db.commit()
        extraction = await db.scalar(select(Extraction))
        await db.refresh(extraction)
        assert extraction is not None and (extraction.attempts, extraction.error) == (attempt, "injoignable")
    assert await _run(settings, down) == {}

    # Un échec n'est pas montré dans l'app.
    email = (await client.get("/v1/me/inbox", headers=headers)).json()["emails"][0]
    assert email["extraction"] is None


async def test_success_after_failure(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    _, address = await _setup(client, outbox)
    await _ingest(db, settings, _manual_forward(address))
    assert await _run(settings, FakeExtractor(error="delai_depasse")) == {"echec": 1}
    await db.execute(update(Extraction).values(updated_at=Extraction.updated_at - timedelta(minutes=11)))
    await db.commit()
    assert await _run(settings, FakeExtractor(ANSWER)) == {"extrait": 1}
    extraction = await db.scalar(select(Extraction))
    await db.refresh(extraction)
    assert extraction is not None and (extraction.attempts, extraction.error) == (2, None)


async def test_what_is_never_read(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    """Refusé, pas reconnu, brut déjà effacé, accord retiré : rien n'est lu."""
    _, address = await _setup(client, outbox)
    refused = await _ingest(db, settings, _manual_forward(address, auth=None, message_id="<1@x>"))
    unknown = await _ingest(
        db,
        settings,
        _manual_forward(address, body="Bonjour, rien à voir.", subject="Coucou", message_id="<2@x>"),
    )
    purged = await _ingest(db, settings, _manual_forward(address, message_id="<3@x>"))
    readable = await _ingest(db, settings, _manual_forward(address, message_id="<4@x>"))
    assert refused.outcome == "refuse"
    assert (await db.get(InboundEmail, unknown.email_id)).status == "non_reconnu"  # type: ignore[union-attr]
    await db.execute(update(InboundEmail).where(InboundEmail.id == purged.email_id).values(raw=None))
    await db.commit()

    # Un seul email est lisible : le 4e.
    fake = FakeExtractor(ANSWER)
    assert await _run(settings, fake) == {"extrait": 1}
    assert await db.scalar(select(Extraction.inbound_email_id)) == readable.email_id

    # Accord retiré (ici sans effacer les emails, pour vérifier que la
    # lecture revérifie l'accord juste avant de lire) : plus rien n'est lu.
    await _ingest(db, settings, _manual_forward(address, message_id="<5@x>"))
    await db.execute(text("UPDATE consents SET revoked_at = now()"))
    await db.commit()
    assert await _run(settings, fake) == {}
    assert len(fake.messages) == 1


async def test_deleting_the_email_deletes_its_fiche(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    headers, address = await _setup(client, outbox)
    result = await _ingest(db, settings, _manual_forward(address))
    await _run(settings, FakeExtractor(ANSWER))
    response = await client.delete(f"/v1/me/inbox/emails/{result.email_id}", headers=headers)
    assert response.status_code == 204
    assert await db.scalar(text("SELECT count(*) FROM extractions")) == 0


def test_reader_is_off_by_default(settings: Settings) -> None:
    assert make_extractor(settings) is None
    on = make_extractor(settings.model_copy(update={"extraction_provider": "ollama"}))
    assert on is not None and on.name == "ollama:qwen2.5:7b"
