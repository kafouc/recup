"""Outils partagés par tous les tests.

Les tests tournent contre une **vraie base PostgreSQL** (``recup_test``) et
non une imitation : verrous, contraintes d'unicité et "ON CONFLICT" ne se
comportent correctement que sur PostgreSQL.

- Au début de la session de tests, la base est vidée puis recréée avec les
  migrations Alembic (on teste donc aussi les migrations).
- Avant chaque test, les tables sont vidées : chaque test part de zéro.
"""

import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession

from alembic import command
from recup.config import Settings
from recup.db.session import make_engine, make_sessionmaker
from recup.email.sender import MemoryEmailSender
from recup.main import create_app

BACKEND_DIR = Path(__file__).resolve().parent.parent
TEST_DATABASE_URL = os.environ.get(
    "RECUP_TEST_DATABASE_URL", "postgresql://recup:recup@localhost:5432/recup_test"
)
TABLES = ["refresh_tokens", "login_codes", "users", "procrastinate_jobs"]


@pytest.fixture(scope="session")
def settings() -> Settings:
    return Settings(
        environment="test",
        database_url=TEST_DATABASE_URL,
        email_backend="memory",
        sentry_dsn=None,
        jwt_secret="secret-de-test-" + "x" * 32,
        hash_key="cle-de-test-" + "y" * 32,
    )


@pytest.fixture(scope="session", autouse=True)
def _migrated_database(settings: Settings) -> Iterator[None]:
    engine = create_engine(settings.sqlalchemy_url)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    engine.dispose()

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.attributes["sqlalchemy_url"] = settings.sqlalchemy_url
    config.attributes["configure_logger"] = False
    command.upgrade(config, "head")
    yield


@pytest.fixture(autouse=True)
def _clean_tables(settings: Settings) -> None:
    engine = create_engine(settings.sqlalchemy_url)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {', '.join(TABLES)} RESTART IDENTITY CASCADE"))
    engine.dispose()


@pytest.fixture
async def client(settings: Settings) -> AsyncIterator[AsyncClient]:
    app = create_app(settings)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        http.app = app  # type: ignore[attr-defined]  # pour accéder à la boîte d'envoi
        yield http
    await app.state.engine.dispose()


@pytest.fixture
def outbox(client: AsyncClient) -> MemoryEmailSender:
    sender: MemoryEmailSender = client.app.state.email_sender  # type: ignore[attr-defined]
    return sender


@pytest.fixture
async def db(settings: Settings) -> AsyncIterator[AsyncSession]:
    """Session directe sur la base, pour préparer ou vérifier des données."""
    engine = make_engine(settings)
    async with make_sessionmaker(engine)() as session:
        yield session
    await engine.dispose()
