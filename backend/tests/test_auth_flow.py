"""Tests du parcours de connexion, de bout en bout via HTTP."""

from datetime import timedelta

from httpx import AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from recup.auth.models import LoginCode
from recup.db.base import utcnow
from recup.email.sender import MemoryEmailSender
from tests.helpers import last_code, login


async def test_first_login_creates_account(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    body = await login(client, outbox)

    assert body["is_new_user"] is True
    assert body["user"]["email"] == "jean@example.com"
    assert body["token_type"] == "bearer"

    me = await client.get("/v1/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["id"] == body["user"]["id"]


async def test_second_login_reuses_account(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    first = await login(client, outbox)
    second = await login(client, outbox, email="  JEAN@example.com ")
    assert second["is_new_user"] is False
    assert second["user"]["id"] == first["user"]["id"]


async def test_email_contains_code_and_goes_to_right_address(
    client: AsyncClient, outbox: MemoryEmailSender
) -> None:
    await client.post("/v1/auth/code", json={"email": "Jean@Example.com"})
    assert outbox.outbox[-1].to == "jean@example.com"
    assert last_code(outbox) in outbox.outbox[-1].subject


async def test_same_answer_whether_account_exists_or_not(
    client: AsyncClient, outbox: MemoryEmailSender
) -> None:
    await login(client, outbox, email="existe@example.com")
    known = await client.post("/v1/auth/code", json={"email": "existe@example.com"})
    unknown = await client.post("/v1/auth/code", json={"email": "inconnu@example.com"})
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()


async def test_invalid_email_is_rejected(client: AsyncClient) -> None:
    response = await client.post("/v1/auth/code", json={"email": "pas-un-email"})
    assert response.status_code == 422


async def test_wrong_code_is_rejected(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    await client.post("/v1/auth/code", json={"email": "jean@example.com"})
    wrong = "000000" if last_code(outbox) != "000000" else "111111"
    response = await client.post("/v1/auth/verify", json={"email": "jean@example.com", "code": wrong})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_code"


async def test_code_is_blocked_after_too_many_attempts(
    client: AsyncClient, outbox: MemoryEmailSender
) -> None:
    await client.post("/v1/auth/code", json={"email": "jean@example.com"})
    good = last_code(outbox)
    wrong = "000000" if good != "000000" else "111111"
    for _ in range(5):
        await client.post("/v1/auth/verify", json={"email": "jean@example.com", "code": wrong})
    # Même le bon code ne passe plus : impossible de deviner en 1 million d'essais.
    response = await client.post("/v1/auth/verify", json={"email": "jean@example.com", "code": good})
    assert response.status_code == 400


async def test_code_cannot_be_used_twice(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    await login(client, outbox)
    response = await client.post(
        "/v1/auth/verify", json={"email": "jean@example.com", "code": last_code(outbox)}
    )
    assert response.status_code == 400


async def test_expired_code_is_rejected(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession
) -> None:
    await client.post("/v1/auth/code", json={"email": "jean@example.com"})
    await db.execute(update(LoginCode).values(expires_at=utcnow() - timedelta(seconds=1)))
    await db.commit()
    response = await client.post(
        "/v1/auth/verify", json={"email": "jean@example.com", "code": last_code(outbox)}
    )
    assert response.status_code == 400


async def test_new_code_replaces_previous_one(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    await client.post("/v1/auth/code", json={"email": "jean@example.com"})
    first = last_code(outbox)
    await client.post("/v1/auth/code", json={"email": "jean@example.com"})
    second = last_code(outbox)
    if first != second:  # une chance sur un million qu'ils soient égaux
        response = await client.post("/v1/auth/verify", json={"email": "jean@example.com", "code": first})
        assert response.status_code == 400
    response = await client.post("/v1/auth/verify", json={"email": "jean@example.com", "code": second})
    assert response.status_code == 200


async def test_too_many_code_requests_are_limited(client: AsyncClient) -> None:
    for _ in range(3):
        assert (await client.post("/v1/auth/code", json={"email": "jean@example.com"})).status_code == 202
    response = await client.post("/v1/auth/code", json={"email": "jean@example.com"})
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "900"
    # La limite est par adresse : quelqu'un d'autre n'est pas bloqué.
    assert (await client.post("/v1/auth/code", json={"email": "autre@example.com"})).status_code == 202


async def test_email_failure_returns_503_and_stores_nothing(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession
) -> None:
    async def broken_send(_: object) -> None:
        raise ConnectionError("SMTP indisponible")

    outbox.send = broken_send  # type: ignore[method-assign]
    response = await client.post("/v1/auth/code", json={"email": "jean@example.com"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "email_delivery_failed"
    assert await db.scalar(select(func.count()).select_from(LoginCode)) == 0


async def test_refresh_gives_new_working_tokens(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    tokens = await login(client, outbox)
    response = await client.post("/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert response.status_code == 200
    new = response.json()
    assert new["refresh_token"] != tokens["refresh_token"]
    me = await client.get("/v1/me", headers={"Authorization": f"Bearer {new['access_token']}"})
    assert me.status_code == 200


async def test_reused_refresh_token_revokes_whole_family(
    client: AsyncClient, outbox: MemoryEmailSender
) -> None:
    tokens = await login(client, outbox)
    rotated = (await client.post("/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})).json()

    # Un voleur rejoue l'ancien jeton...
    replay = await client.post("/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert replay.status_code == 401
    # ... et le jeton légitime le plus récent est révoqué aussi, par prudence.
    legit = await client.post("/v1/auth/refresh", json={"refresh_token": rotated["refresh_token"]})
    assert legit.status_code == 401


async def test_logout_revokes_refresh_token(client: AsyncClient, outbox: MemoryEmailSender) -> None:
    tokens = await login(client, outbox)
    response = await client.post("/v1/auth/logout", json={"refresh_token": tokens["refresh_token"]})
    assert response.status_code == 204
    response = await client.post("/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert response.status_code == 401


async def test_logout_with_unknown_token_is_silent(client: AsyncClient) -> None:
    response = await client.post("/v1/auth/logout", json={"refresh_token": "x" * 43})
    assert response.status_code == 204


async def test_me_requires_a_token(client: AsyncClient) -> None:
    response = await client.get("/v1/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


async def test_me_rejects_garbage_token(client: AsyncClient) -> None:
    response = await client.get("/v1/me", headers={"Authorization": "Bearer nimportequoi"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_token"
