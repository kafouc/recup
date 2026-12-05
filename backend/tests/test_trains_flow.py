"""Trains en retard de bout en bout : fiche vérifiée -> trajet -> montant dû
-> demande suivie jusqu'à « Argent versé »."""

from typing import Any

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from recup.config import Settings
from recup.email.sender import MemoryEmailSender
from recup.trains.models import Trip
from tests.emails import FORWARDED_SNCF_BODY
from tests.helpers import login
from tests.test_inbound_flow import _ingest, _manual_forward, _setup

# Voyages en 2030 : le délai de 90 jours n'est pas dépassé, quel que soit
# le jour où les tests tournent.
BOOKING: dict[str, Any] = {
    "booking_reference": "QXZ7KL",
    "total_price": 80.0,
    "segments": [
        {
            "carrier": "TGV INOUI",
            "train_number": "6611",
            "origin": "Paris Gare de Lyon",
            "destination": "Lyon Part-Dieu",
            "departure": "2030-12-12T10:12",
            "arrival": "2030-12-12T12:08",
        }
    ],
}
DELAY_NOTICE: dict[str, Any] = {
    "mode": "train",
    "carrier": None,
    "service_number": "TGV 6611",
    "origin": "Paris",
    "destination": "Lyon",
    "scheduled_departure": "2030-12-12T10:12",
    "delay_minutes": 75,
    "cancelled": False,
}
DELAY_BODY = FORWARDED_SNCF_BODY.replace(
    "Subject: Confirmation de votre réservation", "Subject: Votre train a du retard"
)


async def _confirm(
    client: AsyncClient,
    db: AsyncSession,
    settings: Settings,
    headers: dict[str, str],
    address: str,
    fields: dict[str, Any],
    *,
    body: str = FORWARDED_SNCF_BODY,
    message_id: str = "<1@x>",
) -> str:
    """Un email reçu, puis sa fiche vérifiée par l'utilisateur. Renvoie l'id de l'email."""
    result = await _ingest(db, settings, _manual_forward(address, body=body, message_id=message_id))
    response = await client.put(
        f"/v1/me/inbox/emails/{result.email_id}/fiche", json={"fields": fields}, headers=headers
    )
    assert response.status_code == 200, response.text
    return str(result.email_id)


async def _trains(client: AsyncClient, headers: dict[str, str]) -> dict[str, Any]:
    response = await client.get("/v1/me/trains", headers=headers)
    assert response.status_code == 200, response.text
    data: dict[str, Any] = response.json()
    return data


async def test_booking_then_delay_notice_gives_a_compensation(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    headers, address = await _setup(client, outbox)
    await _confirm(client, db, settings, headers, address, BOOKING)

    trip = (await _trains(client, headers))["trips"][0]
    assert (trip["source"], trip["train_number"], trip["booking_reference"]) == (
        "reservation",
        "6611",
        "QXZ7KL",
    )
    assert (trip["travel_date"], trip["price_cents"], trip["price_source"]) == (
        "2030-12-12",
        8000,
        "reservation",
    )
    assert trip["compensation"]["status"] == "a_completer"
    assert trip["compensation"]["missing"] == ["delay"]

    # L'avis de retard du même train, le même jour, complète le même trajet.
    await _confirm(client, db, settings, headers, address, DELAY_NOTICE, body=DELAY_BODY, message_id="<2@x>")
    data = await _trains(client, headers)
    assert len(data["trips"]) == 1
    trip = data["trips"][0]
    assert (trip["delay_minutes"], trip["delay_source"]) == (75, "avis_transporteur")
    assert trip["origin"] == "Paris Gare de Lyon"  # l'avis ne remplace pas ce qu'on sait déjà
    compensation = trip["compensation"]
    assert (compensation["scheme"], compensation["status"], compensation["reliability"]) == (
        "g30",
        "a_reclamer",
        "calcule",
    )
    assert (compensation["percent"], compensation["amount_cents"], compensation["payment"]) == (
        25,
        2000,
        "au_choix",
    )
    assert compensation["deadline"] == "2031-03-12"
    assert compensation["info_url"].startswith("https://")
    assert data["pending_cents"] == 2000 and data["recovered_cents"] == 0

    # Chiffré en base : ni le numéro de train ni la référence en clair.
    row = await db.scalar(select(Trip))
    assert row is not None and b"6611" not in row.details and b"QXZ7KL" not in row.details


async def test_delay_notice_first_then_booking(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    headers, address = await _setup(client, outbox)
    await _confirm(client, db, settings, headers, address, DELAY_NOTICE, body=DELAY_BODY)
    trip = (await _trains(client, headers))["trips"][0]
    assert (trip["source"], trip["carrier"], trip["price_cents"]) == ("avis_retard", None, None)
    # Merchant « SNCF Connect » : la marque n'est pas connue, on la demande.
    assert trip["compensation"]["missing"] == ["carrier"]

    await _confirm(client, db, settings, headers, address, BOOKING, message_id="<2@x>")
    data = await _trains(client, headers)
    assert len(data["trips"]) == 1
    trip = data["trips"][0]
    assert (trip["source"], trip["carrier"], trip["delay_minutes"]) == ("reservation", "TGV INOUI", 75)
    assert trip["compensation"]["amount_cents"] == 2000


async def test_round_trip_price_is_asked_and_removed_lines_disappear(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    headers, address = await _setup(client, outbox)
    back = {
        **BOOKING["segments"][0],
        "train_number": "6620",
        "departure": "2030-12-14T18:00",
        "arrival": None,
    }
    round_trip = {**BOOKING, "segments": [BOOKING["segments"][0], back]}
    email_id = await _confirm(client, db, settings, headers, address, round_trip)

    trips = (await _trains(client, headers))["trips"]
    assert [t["train_number"] for t in trips] == ["6620", "6611"]  # le plus récent d'abord
    # Prix total d'un aller-retour : on ne sait pas comment il se partage.
    assert all(t["price_cents"] is None for t in trips)

    # Corrigé : il n'y avait qu'un aller. Le retour disparaît.
    response = await client.put(
        f"/v1/me/inbox/emails/{email_id}/fiche", json={"fields": BOOKING}, headers=headers
    )
    assert response.status_code == 200
    trips = (await _trains(client, headers))["trips"]
    assert [(t["train_number"], t["price_cents"]) for t in trips] == [("6611", 8000)]


async def test_manual_trip_and_full_claim_follow_up(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    tokens = await login(client, outbox)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    response = await client.post(
        "/v1/me/trains",
        json={"carrier": "Intercités", "train_number": "3611", "departure": "2030-12-01T08:00:00+01:00"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    trip = response.json()
    assert (trip["source"], trip["departure"], trip["travel_date"]) == (
        "saisie",
        "2030-12-01T08:00:00",
        "2030-12-01",
    )
    trip_id = trip["id"]
    assert trip["compensation"]["missing"] == ["delay"]

    # Rien à réclamer tant qu'il manque une information.
    response = await client.put(f"/v1/me/trains/{trip_id}/claim", json={"status": "envoyee"}, headers=headers)
    assert (response.status_code, response.json()["error"]["code"]) == (409, "claim_not_allowed")

    # Retard déclaré, prix saisi : 2 h 10 de retard, 50 %.
    response = await client.patch(
        f"/v1/me/trains/{trip_id}", json={"delay_minutes": 130, "price_cents": 4590}, headers=headers
    )
    trip = response.json()
    assert (trip["delay_source"], trip["price_source"]) == ("declaration_utilisateur", "utilisateur")
    assert (trip["compensation"]["percent"], trip["compensation"]["amount_cents"]) == (50, 2295)
    assert trip["train_number"] == "3611"  # un champ non envoyé ne change pas

    for status in ("envoyee", "reponse_recue"):
        response = await client.put(
            f"/v1/me/trains/{trip_id}/claim", json={"status": status}, headers=headers
        )
        assert response.status_code == 200, response.text
    claim = response.json()["claim"]
    assert (claim["status"], claim["expected_cents"]) == ("reponse_recue", 2295)
    assert claim["sent_at"] is not None and claim["answered_at"] is not None and claim["paid_at"] is None

    response = await client.put(
        f"/v1/me/trains/{trip_id}/claim", json={"status": "argent_verse"}, headers=headers
    )
    assert (response.status_code, response.json()["error"]["code"]) == (409, "claim_not_allowed")
    response = await client.put(
        f"/v1/me/trains/{trip_id}/claim",
        json={"status": "argent_verse", "received_cents": 2295},
        headers=headers,
    )
    assert response.json()["claim"]["paid_at"] is not None
    data = await _trains(client, headers)
    assert (data["pending_cents"], data["recovered_cents"]) == (0, 2295)

    # Noté par erreur : on annule le suivi.
    response = await client.delete(f"/v1/me/trains/{trip_id}/claim", headers=headers)
    assert response.json()["claim"] is None
    data = await _trains(client, headers)
    assert (data["pending_cents"], data["recovered_cents"]) == (2295, 0)


async def test_ouigo_pays_without_a_claim(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    tokens = await login(client, outbox)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    trip = (
        await client.post(
            "/v1/me/trains",
            json={
                "carrier": "OUIGO",
                "departure": "2030-12-01T08:00",
                "delay_minutes": 65,
                "price_cents": 2500,
            },
            headers=headers,
        )
    ).json()
    assert (trip["compensation"]["status"], trip["compensation"]["amount_cents"]) == ("automatique", 625)
    # Pas de demande à envoyer...
    response = await client.put(
        f"/v1/me/trains/{trip['id']}/claim", json={"status": "envoyee"}, headers=headers
    )
    assert response.status_code == 409
    # ... mais on peut noter l'argent reçu.
    response = await client.put(
        f"/v1/me/trains/{trip['id']}/claim",
        json={"status": "argent_verse", "received_cents": 625},
        headers=headers,
    )
    claim = response.json()["claim"]
    assert (claim["status"], claim["sent_at"], claim["received_cents"]) == ("argent_verse", None, 625)


async def test_trips_of_someone_else_and_invalid_input(
    client: AsyncClient, outbox: MemoryEmailSender
) -> None:
    mine = await login(client, outbox)
    headers = {"Authorization": f"Bearer {mine['access_token']}"}
    trip_id = (
        await client.post("/v1/me/trains", json={"departure": "2030-12-01T08:00"}, headers=headers)
    ).json()["id"]
    other = await login(client, outbox, "lea@example.com")
    other_headers = {"Authorization": f"Bearer {other['access_token']}"}

    assert (await _trains(client, other_headers))["trips"] == []
    for method, path, body in [
        ("PATCH", f"/v1/me/trains/{trip_id}", {"delay_minutes": 90}),
        ("PUT", f"/v1/me/trains/{trip_id}/claim", {"status": "envoyee"}),
        ("DELETE", f"/v1/me/trains/{trip_id}", None),
    ]:
        response = await client.request(method, path, json=body, headers=other_headers)
        assert (response.status_code, response.json()["error"]["code"]) == (404, "trip_not_found")

    for body in ({"price_cents": -1}, {"delay_minutes": "beaucoup"}, {"inconnu": 1}):
        response = await client.patch(f"/v1/me/trains/{trip_id}", json=body, headers=headers)
        assert response.status_code == 422
    assert (await client.post("/v1/me/trains", json={}, headers=headers)).status_code == 422

    assert (await client.delete(f"/v1/me/trains/{trip_id}", headers=headers)).status_code == 204
    assert (await _trains(client, headers))["trips"] == []
    assert (await client.get("/v1/me/trains")).status_code == 401


async def test_deleting_the_email_keeps_the_trip_and_its_claim(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    headers, address = await _setup(client, outbox)
    email_id = await _confirm(client, db, settings, headers, address, BOOKING)
    trip_id = (await _trains(client, headers))["trips"][0]["id"]
    await client.patch(f"/v1/me/trains/{trip_id}", json={"delay_minutes": 40}, headers=headers)
    await client.put(f"/v1/me/trains/{trip_id}/claim", json={"status": "envoyee"}, headers=headers)

    assert (await client.delete(f"/v1/me/inbox/emails/{email_id}", headers=headers)).status_code == 204
    trip = (await _trains(client, headers))["trips"][0]
    assert (trip["source"], trip["train_number"], trip["claim"]["status"]) == ("saisie", "6611", "envoyee")


async def test_flight_delay_notice_creates_no_train_trip(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession, settings: Settings
) -> None:
    headers, address = await _setup(client, outbox)
    flight = {**DELAY_NOTICE, "mode": "vol", "service_number": "AF1234"}
    await _confirm(client, db, settings, headers, address, flight, body=DELAY_BODY)
    assert (await _trains(client, headers))["trips"] == []


async def test_deadline_passed(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    tokens = await login(client, outbox)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    await client.post(
        "/v1/me/trains",
        json={
            "carrier": "TGV INOUI",
            "departure": "2026-01-02T08:00",
            "delay_minutes": 50,
            "price_cents": 1000,
        },
        headers=headers,
    )
    trip = (await _trains(client, headers))["trips"][0]
    assert trip["compensation"]["status"] == "delai_depasse"
    # Un montant qu'on ne peut plus demander ne compte pas dans le total.
    assert (await _trains(client, headers))["pending_cents"] == 0
