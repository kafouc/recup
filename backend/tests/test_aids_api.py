import json

import httpx
from httpx import AsyncClient

from recup.email.sender import MemoryEmailSender
from tests.conftest import FakeService
from tests.helpers import login
from tests.profiles_factory import BASE


def _openfisca_reply(period: str, apl: float, ppa: float) -> dict:
    return {
        "familles": {"famille": {"aide_logement": {period: apl}, "ppa": {period: ppa}, "rsa": {period: 0}}},
        "individus": {
            "moi": {
                "bourse_criteres_sociaux": {period: 0},
                "bourse_criteres_sociaux_eligibilite": {period: False},
            }
        },
    }


async def _logged_in_with_profile(client: AsyncClient, outbox: MemoryEmailSender) -> dict[str, str]:
    tokens = await login(client, outbox)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert (await client.put("/v1/me/profile", json=BASE, headers=headers)).status_code == 200
    return headers


def _answer_with(fake: FakeService, apl: float, ppa: float) -> None:
    """Fait répondre le faux OpenFisca pour la période demandée (le mois courant)."""

    def reply_for(request: httpx.Request) -> dict:
        period = next(iter(json.loads(request.content)["familles"]["famille"]["aide_logement"]))
        return _openfisca_reply(period, apl, ppa)

    fake.reply_for = reply_for
    fake.headers = {"Country-Package": "openfisca-france", "Country-Package-Version": "177.1.6"}


async def test_simulate_then_read_latest(
    client: AsyncClient, outbox: MemoryEmailSender, fake_openfisca: FakeService
) -> None:
    headers = await _logged_in_with_profile(client, outbox)
    _answer_with(fake_openfisca, apl=230, ppa=335.32)

    response = await client.post("/v1/me/aids/simulate", headers=headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total_monthly_cents"] == 23_000 + 33_532
    assert body["total_yearly_cents"] == (23_000 + 33_532) * 12
    assert body["engine_version"] == "openfisca-france 177.1.6"
    assert {a["id"] for a in body["aids"]} == {"aide_logement", "ppa"}

    latest = await client.get("/v1/me/aids/latest", headers=headers)
    assert latest.status_code == 200
    assert latest.json()["total_monthly_cents"] == body["total_monthly_cents"]


async def test_simulate_without_profile(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    tokens = await login(client, outbox)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    response = await client.post("/v1/me/aids/simulate", headers=headers)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "profile_missing"
    assert (await client.get("/v1/me/aids/latest", headers=headers)).status_code == 404


async def test_openfisca_down_gives_503_and_saves_nothing(
    client: AsyncClient, outbox: MemoryEmailSender, fake_openfisca: FakeService
) -> None:
    headers = await _logged_in_with_profile(client, outbox)
    fake_openfisca.status_code = 500
    response = await client.post("/v1/me/aids/simulate", headers=headers)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "aids_engine_unavailable"
    assert (await client.get("/v1/me/aids/latest", headers=headers)).status_code == 404


async def test_simulations_are_private(
    client: AsyncClient, outbox: MemoryEmailSender, fake_openfisca: FakeService
) -> None:
    alice = await _logged_in_with_profile(client, outbox)
    _answer_with(fake_openfisca, apl=100, ppa=0)
    assert (await client.post("/v1/me/aids/simulate", headers=alice)).status_code == 200

    bob_tokens = await login(client, outbox, "bob@example.com")
    bob = {"Authorization": f"Bearer {bob_tokens['access_token']}"}
    assert (await client.get("/v1/me/aids/latest", headers=bob)).status_code == 404
