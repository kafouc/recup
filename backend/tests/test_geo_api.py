from httpx import AsyncClient

from recup.email.sender import MemoryEmailSender
from tests.conftest import FakeService
from tests.helpers import login


async def test_communes_for_postal_code(
    client: AsyncClient, outbox: MemoryEmailSender, fake_geo: FakeService
) -> None:
    tokens = await login(client, outbox)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    fake_geo.reply = [{"nom": "Pontoise", "code": "95500"}, {"nom": "Cergy", "code": "95127"}]

    response = await client.get("/v1/geo/communes", params={"code_postal": "95000"}, headers=headers)
    assert response.status_code == 200
    assert response.json() == [{"code": "95127", "name": "Cergy"}, {"code": "95500", "name": "Pontoise"}]

    # Deuxième appel : servi depuis le cache, l'API externe n'est pas rappelée.
    await client.get("/v1/geo/communes", params={"code_postal": "95000"}, headers=headers)
    assert len(fake_geo.requests) == 1
    assert fake_geo.requests[0].url.params["codePostal"] == "95000"


async def test_communes_requires_login_and_valid_code(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    assert (await client.get("/v1/geo/communes", params={"code_postal": "95000"})).status_code == 401
    tokens = await login(client, outbox)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    response = await client.get("/v1/geo/communes", params={"code_postal": "950"}, headers=headers)
    assert response.status_code == 422


async def test_geo_down_gives_503(
    client: AsyncClient, outbox: MemoryEmailSender, fake_geo: FakeService
) -> None:
    tokens = await login(client, outbox)
    fake_geo.status_code = 502
    response = await client.get(
        "/v1/geo/communes",
        params={"code_postal": "95000"},
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert response.status_code == 503
