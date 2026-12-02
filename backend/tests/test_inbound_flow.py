"""Emails transférés de bout en bout : accord, adresse, réception, liste,
suppression, arrêt. Les règles anti-usurpation sont testées une par une."""

import uuid
from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from recup.config import Settings
from recup.consents.service import CURRENT_TEXT_VERSIONS
from recup.core.crypto import FieldCipher
from recup.db.base import utcnow
from recup.db.session import make_engine, make_sessionmaker
from recup.email.sender import MemoryEmailSender
from recup.inbound import ingest as ingest_module
from recup.inbound.imap import FetchedMessage, ImapMailbox
from recup.inbound.ingest import ingest
from recup.inbound.models import InboundEmail
from recup.inbound.service import purge_expired_raw
from recup.inbound.tasks import poll_mailbox
from tests.emails import FORWARDED_SNCF_BODY, USER_EMAIL, auth_results, build_email
from tests.helpers import login

VERSION = CURRENT_TEXT_VERSIONS["traitement_emails"]


async def _setup(client: AsyncClient, outbox: MemoryEmailSender, email: str = USER_EMAIL) -> tuple[dict, str]:
    """Connexion + accord + adresse. Renvoie (en-têtes, adresse de transfert)."""
    tokens = await login(client, outbox, email)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    response = await client.put(
        "/v1/me/consents/traitement_emails", json={"text_version": VERSION}, headers=headers
    )
    assert response.status_code == 204, response.text
    inbox = await client.get("/v1/me/inbox", headers=headers)
    assert inbox.status_code == 200, inbox.text
    return headers, inbox.json()["address"]


async def _ingest(db: AsyncSession, settings: Settings, raw: bytes) -> ingest_module.IngestResult:
    result = await ingest(db, settings, FieldCipher(settings.data_encryption_key), raw)
    await db.commit()
    return result


def _manual_forward(address: str, **overrides: object) -> bytes:
    """Transfert manuel authentique : From = l'utilisateur, validé par Gmail."""
    params: dict = {
        "to": address,
        "body": FORWARDED_SNCF_BODY,
        "auth": auth_results(dkim="example.com", spf_mailfrom=USER_EMAIL, dmarc_from="example.com"),
    }
    params.update(overrides)
    return build_email(**params)


# --- Accord ----------------------------------------------------------------------


async def test_inbox_requires_consent(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    tokens = await login(client, outbox)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    response = await client.get("/v1/me/inbox", headers=headers)
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "consent_required"
    consents = (await client.get("/v1/me/consents", headers=headers)).json()
    assert consents == [
        {
            "purpose": "traitement_emails",
            "granted": False,
            "granted_at": None,
            "current_text_version": VERSION,
        }
    ]


async def test_outdated_consent_text_is_refused(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    tokens = await login(client, outbox)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    response = await client.put(
        "/v1/me/consents/traitement_emails", json={"text_version": "2020-01"}, headers=headers
    )
    assert response.status_code == 409


async def test_unknown_purpose_is_rejected(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    tokens = await login(client, outbox)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    response = await client.put("/v1/me/consents/publicite", json={"text_version": VERSION}, headers=headers)
    assert response.status_code == 422


# --- Réception -------------------------------------------------------------------


async def test_manual_forward_is_accepted_and_listed(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    headers, address = await _setup(client, outbox)
    assert address.startswith("recup.test+") and address.endswith("@gmail.com")

    result = await _ingest(db, settings, _manual_forward(address))
    assert result.outcome == "accepte"

    emails = (await client.get("/v1/me/inbox", headers=headers)).json()["emails"]
    assert len(emails) == 1
    email = emails[0]
    assert email["status"] == "analyse"
    assert email["forwarding_mode"] == "manuel"
    assert (email["kind"], email["merchant"]) == ("train", "SNCF Connect")
    assert email["subject"] == "Confirmation de votre réservation"

    # Le contenu est chiffré en base.
    raw = await db.scalar(text("SELECT raw FROM inbound_emails"))
    assert raw is not None and b"SNCF" not in raw


async def test_same_email_twice_is_a_duplicate(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    _, address = await _setup(client, outbox)
    assert (await _ingest(db, settings, _manual_forward(address))).outcome == "accepte"
    assert (await _ingest(db, settings, _manual_forward(address))).outcome == "doublon"


async def test_spoofed_sender_without_authentication_is_refused(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    """Quelqu'un écrit "From: jean@example.com" sans être Jean : Gmail ne valide rien."""
    headers, address = await _setup(client, outbox)
    raw = _manual_forward(address, auth="mx.google.com; spf=fail smtp.mailfrom=jean@example.com; dmarc=fail")
    assert (await _ingest(db, settings, raw)).outcome == "refuse"
    email = (await client.get("/v1/me/inbox", headers=headers)).json()["emails"][0]
    assert (email["status"], email["rejection_reason"]) == ("refuse", "expediteur_non_autorise")
    assert email["subject"] is None  # rien du contenu n'est gardé
    assert await db.scalar(text("SELECT raw FROM inbound_emails")) is None


async def test_forged_authentication_header_from_another_server_is_ignored(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    _, address = await _setup(client, outbox)
    forged = auth_results(dkim="example.com", dmarc_from="example.com", authserv="mx.pirate.example")
    assert (await _ingest(db, settings, _manual_forward(address, auth=forged))).outcome == "refuse"


async def test_other_sender_is_refused(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    """Un vrai email authentifié, mais d'une autre personne que l'utilisateur."""
    _, address = await _setup(client, outbox)
    raw = _manual_forward(
        address,
        sender="pirate@evil.example",
        auth=auth_results(dkim="evil.example", spf_mailfrom="pirate@evil.example", dmarc_from="evil.example"),
    )
    assert (await _ingest(db, settings, raw)).outcome == "refuse"


async def test_automatic_forward_from_users_mailbox(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    """Règle de transfert Gmail : From d'origine (SNCF), enveloppe = la boîte de Jean."""
    headers, address = await _setup(client, outbox)
    envelope = "jean+caf_=" + address.replace("@", "=") + "@example.com"
    raw = build_email(
        to=address,
        sender="SNCF Connect <noreply@sncf-connect.com>",
        subject="Votre train a du retard",
        return_path=envelope,
        auth=auth_results(dkim="sncf-connect.com", spf_mailfrom=envelope, dmarc_from="sncf-connect.com"),
    )
    assert (await _ingest(db, settings, raw)).outcome == "accepte"
    email = (await client.get("/v1/me/inbox", headers=headers)).json()["emails"][0]
    assert (email["forwarding_mode"], email["kind"]) == ("automatique", "perturbation")


async def test_automatic_forward_with_fake_merchant_is_refused(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    """L'enveloppe est bien celle de Jean, mais le "SNCF" d'origine n'est pas signé."""
    _, address = await _setup(client, outbox)
    envelope = "jean+caf_=x@example.com"
    raw = build_email(
        to=address,
        sender="SNCF Connect <noreply@sncf-connect.com>",
        return_path=envelope,
        auth=auth_results(spf_mailfrom=envelope),
    )
    assert (await _ingest(db, settings, raw)).outcome == "refuse"


async def test_gmail_forwarding_confirmation_code_is_shown(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    headers, address = await _setup(client, outbox)
    raw = build_email(
        to=address,
        sender="Équipe Gmail <forwarding-noreply@google.com>",
        subject="(#123456789) Confirmation de transfert Gmail",
        body="jean@example.com souhaite transférer ses emails.\nCode de confirmation : 123456789",
        auth=auth_results(dkim="google.com", dmarc_from="google.com"),
    )
    assert (await _ingest(db, settings, raw)).outcome == "accepte"
    email = (await client.get("/v1/me/inbox", headers=headers)).json()["emails"][0]
    assert (email["kind"], email["confirmation_code"]) == ("confirmation_transfert", "123456789")


async def test_only_top_delivered_to_header_is_trusted(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    """Un "Delivered-To" glissé par l'expéditeur, sous celui de Gmail, est ignoré."""
    _, victim_address = await _setup(client, outbox)
    raw = _manual_forward(victim_address, delivered_to=["recup.test+zzzzzzzzzz@gmail.com", victim_address])
    assert (await _ingest(db, settings, raw)).outcome == "adresse_inconnue"


async def test_unknown_address(db: AsyncSession, settings: Settings) -> None:
    raw = _manual_forward("recup.test+zzzzzzzzzz@gmail.com")
    assert (await _ingest(db, settings, raw)).outcome == "adresse_inconnue"


async def test_too_big_email_is_refused(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    _, address = await _setup(client, outbox)
    small = settings.model_copy(update={"inbound_max_bytes": 100})
    result = await _ingest(db, small, _manual_forward(address))
    assert result.outcome == "refuse"
    email = await db.get(InboundEmail, result.email_id)
    assert email is not None and email.rejection_reason == "trop_volumineux"


async def test_daily_limit(
    client: AsyncClient,
    outbox: MemoryEmailSender,
    db: AsyncSession,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, address = await _setup(client, outbox)
    monkeypatch.setattr(ingest_module, "MAX_EMAILS_PER_DAY", 1)
    assert (await _ingest(db, settings, _manual_forward(address, message_id="<1@x>"))).outcome == "accepte"
    assert (
        await _ingest(db, settings, _manual_forward(address, message_id="<2@x>"))
    ).outcome == "limite_atteinte"


# --- Gestion par l'utilisateur ---------------------------------------------------


async def test_regenerate_address_disables_the_old_one(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    headers, old_address = await _setup(client, outbox)
    response = await client.post("/v1/me/inbox/address/regenerate", headers=headers)
    new_address = response.json()["address"]
    assert new_address != old_address
    assert (await _ingest(db, settings, _manual_forward(old_address))).outcome == "adresse_inconnue"
    assert (await _ingest(db, settings, _manual_forward(new_address))).outcome == "accepte"


async def test_delete_email_and_privacy_between_users(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    alice, address = await _setup(client, outbox)
    result = await _ingest(db, settings, _manual_forward(address))
    bob, _ = await _setup(client, outbox, "bob@example.com")

    # Bob ne voit pas l'email de Jean et ne peut pas le supprimer.
    assert (await client.get("/v1/me/inbox", headers=bob)).json()["emails"] == []
    assert (await client.delete(f"/v1/me/inbox/emails/{result.email_id}", headers=bob)).status_code == 404

    assert (await client.delete(f"/v1/me/inbox/emails/{result.email_id}", headers=alice)).status_code == 204
    assert (await client.get("/v1/me/inbox", headers=alice)).json()["emails"] == []
    assert (await client.delete(f"/v1/me/inbox/emails/{uuid.uuid4()}", headers=alice)).status_code == 404


async def test_stop_forwarding_erases_everything(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    headers, address = await _setup(client, outbox)
    await _ingest(db, settings, _manual_forward(address))
    assert (await client.delete("/v1/me/consents/traitement_emails", headers=headers)).status_code == 204

    assert await db.scalar(text("SELECT count(*) FROM inbound_emails")) == 0
    assert await db.scalar(text("SELECT count(*) FROM inbound_addresses")) == 0
    assert (await client.get("/v1/me/inbox", headers=headers)).status_code == 403
    # L'ancienne adresse ne marche plus.
    assert (
        await _ingest(db, settings, _manual_forward(address, message_id="<new@x>"))
    ).outcome == "adresse_inconnue"
    # L'historique de l'accord est gardé (preuve), avec la date de retrait.
    assert await db.scalar(text("SELECT count(*) FROM consents WHERE revoked_at IS NOT NULL")) == 1


async def test_account_deletion_cascades(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    _, address = await _setup(client, outbox)
    await _ingest(db, settings, _manual_forward(address))
    await db.execute(text("DELETE FROM users"))
    await db.commit()
    for table in ("inbound_emails", "inbound_addresses", "consents"):
        assert await db.scalar(text(f"SELECT count(*) FROM {table}")) == 0  # noqa: S608


# --- Tâches de fond --------------------------------------------------------------


async def test_purge_erases_raw_after_retention(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    headers, address = await _setup(client, outbox)
    result = await _ingest(db, settings, _manual_forward(address))
    assert await purge_expired_raw(db) == 0  # pas encore expiré
    await db.execute(
        update(InboundEmail)
        .where(InboundEmail.id == result.email_id)
        .values(raw_purge_at=utcnow() - timedelta(hours=1))
    )
    assert await purge_expired_raw(db) == 1
    await db.commit()
    assert await db.scalar(select(InboundEmail.raw)) is None
    # Les informations extraites restent visibles.
    email = (await client.get("/v1/me/inbox", headers=headers)).json()["emails"][0]
    assert email["merchant"] == "SNCF Connect"


class _FakeMailbox(ImapMailbox):
    def __init__(self, messages: list[FetchedMessage]) -> None:
        self.messages = messages
        self.deleted: list[bytes] = []

    def fetch(self, limit: int = 50) -> list[FetchedMessage]:
        return self.messages[:limit]

    def delete(self, uids: list[bytes]) -> None:
        self.deleted.extend(uids)


async def test_poll_mailbox_ingests_and_deletes(
    client: AsyncClient, outbox: MemoryEmailSender, settings: Settings
) -> None:
    _, address = await _setup(client, outbox)
    mailbox = _FakeMailbox(
        [
            FetchedMessage(b"1", _manual_forward(address, message_id="<a@x>")),
            FetchedMessage(b"2", _manual_forward("recup.test+zzzzzzzzzz@gmail.com")),
            FetchedMessage(b"3", b"\xff\xfe pas un email"),
        ]
    )
    engine = make_engine(settings)
    try:
        counts = await poll_mailbox(mailbox, settings, make_sessionmaker(engine))
    finally:
        await engine.dispose()
    assert counts == {"accepte": 1, "adresse_inconnue": 2}
    # Tout ce qui a été traité (même ignoré) est supprimé de la boîte.
    assert mailbox.deleted == [b"1", b"2", b"3"]


@pytest.mark.parametrize(("environment", "expected"), [("dev", "accepte"), ("test", "refuse")])
async def test_without_trusted_server_only_dev_skips_checks(
    client: AsyncClient,
    outbox: MemoryEmailSender,
    db: AsyncSession,
    settings: Settings,
    environment: str,
    expected: str,
) -> None:
    """Sans serveur de confiance, la vérification est sautée en dev seulement
    (injection en local) ; partout ailleurs, l'email est refusé."""
    _, address = await _setup(client, outbox)
    unchecked = settings.model_copy(update={"inbound_trusted_authserv_id": None, "environment": environment})
    raw = _manual_forward(address, auth=None)
    assert (await _ingest(db, unchecked, raw)).outcome == expected
