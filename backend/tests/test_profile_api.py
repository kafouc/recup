from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from recup.email.sender import MemoryEmailSender
from tests.helpers import login
from tests.profiles_factory import BASE


def _auth(tokens: dict) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens['access_token']}"}


async def test_profile_requires_login(client: AsyncClient) -> None:
    assert (await client.get("/v1/me/profile")).status_code == 401
    assert (await client.put("/v1/me/profile", json=BASE)).status_code == 401


async def test_new_user_has_no_profile(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    tokens = await login(client, outbox)
    assert tokens["user"]["has_profile"] is False
    response = await client.get("/v1/me/profile", headers=_auth(tokens))
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "profile_not_found"


async def test_save_then_read_profile(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    headers = _auth(await login(client, outbox))
    response = await client.put("/v1/me/profile", json=BASE, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["rent_cents"] == 55_000

    read = await client.get("/v1/me/profile", headers=headers)
    assert read.json()["commune_code"] == "95127"
    assert (await client.get("/v1/me", headers=headers)).json()["has_profile"] is True

    # Une deuxième écriture remplace la première.
    await client.put("/v1/me/profile", json=BASE | {"rent_cents": 60_000}, headers=headers)
    assert (await client.get("/v1/me/profile", headers=headers)).json()["rent_cents"] == 60_000


async def test_invalid_profile_is_rejected(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    headers = _auth(await login(client, outbox))
    response = await client.put("/v1/me/profile", json=BASE | {"rent_cents": None}, headers=headers)
    assert response.status_code == 422


async def test_profile_is_encrypted_in_database(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession
) -> None:
    headers = _auth(await login(client, outbox))
    await client.put("/v1/me/profile", json=BASE, headers=headers)
    raw = await db.scalar(text("SELECT answers FROM profiles"))
    assert raw is not None
    assert b"95127" not in raw and b"salarie" not in raw


async def test_each_user_only_sees_their_own_profile(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    alice = _auth(await login(client, outbox, "alice@example.com"))
    bob = _auth(await login(client, outbox, "bob@example.com"))
    await client.put("/v1/me/profile", json=BASE, headers=alice)
    assert (await client.get("/v1/me/profile", headers=bob)).status_code == 404


async def test_profile_deleted_with_account(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession
) -> None:
    headers = _auth(await login(client, outbox))
    await client.put("/v1/me/profile", json=BASE, headers=headers)
    await db.execute(text("DELETE FROM users"))
    await db.commit()
    assert await db.scalar(text("SELECT count(*) FROM profiles")) == 0
