"""Santé de l'API, configuration et purge."""

from datetime import timedelta

import pytest
from httpx import AsyncClient
from pydantic import ValidationError
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from recup.auth.models import LoginCode, RefreshToken
from recup.auth.tasks import purge_expired_auth_data
from recup.config import Settings
from recup.db.base import utcnow
from recup.email.sender import MemoryEmailSender
from tests.helpers import login


async def test_health(client: AsyncClient) -> None:
    assert (await client.get("/health")).json() == {"status": "ok"}
    assert (await client.get("/health/ready")).json() == {"status": "ok"}


def test_production_refuses_dev_secrets() -> None:
    with pytest.raises(ValidationError):
        Settings(environment="production")


def test_production_refuses_console_emails() -> None:
    with pytest.raises(ValidationError):
        Settings(environment="production", jwt_secret="a" * 40, hash_key="b" * 40, email_backend="console")


async def test_purge_removes_only_old_data(
    client: AsyncClient, outbox: MemoryEmailSender, db: AsyncSession
) -> None:
    await login(client, outbox)  # crée 1 code (utilisé) et 1 jeton
    await client.post("/v1/auth/code", json={"email": "autre@example.com"})  # 1 code récent

    # On vieillit artificiellement les données de jean.
    old = utcnow() - timedelta(days=40)
    await db.execute(update(RefreshToken).values(expires_at=old))
    await db.execute(update(LoginCode).where(LoginCode.consumed_at.is_not(None)).values(expires_at=old))
    await db.commit()

    codes, tokens = await purge_expired_auth_data(db)
    await db.commit()

    assert (codes, tokens) == (1, 1)
    assert await db.scalar(select(func.count()).select_from(LoginCode)) == 1


def test_sentry_events_are_scrubbed() -> None:
    from recup.core.observability import _scrub_event

    event = {
        "request": {
            "data": {"email": "jean@example.com", "code": "123456"},
            "cookies": {"a": "b"},
            "headers": {"Authorization": "Bearer abc", "Content-Type": "application/json"},
        },
        "user": {"email": "jean@example.com"},
    }
    scrubbed = _scrub_event(event, None)
    assert "data" not in scrubbed["request"] and "cookies" not in scrubbed["request"]
    assert scrubbed["request"]["headers"]["Authorization"] == "[filtré]"
    assert "user" not in scrubbed
