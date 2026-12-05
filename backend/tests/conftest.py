"""Outils partagés par tous les tests.

Les tests tournent contre une **vraie base PostgreSQL** (``recup_test``) et
non une imitation : verrous, contraintes d'unicité et "ON CONFLICT" ne se
comportent correctement que sur PostgreSQL.

- Au début de la session de tests, la base est vidée puis recréée avec les
  migrations Alembic (on teste donc aussi les migrations).
- Avant chaque test, les tables sont vidées : chaque test part de zéro.
"""

import os
from collections.abc import AsyncIterator, Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession

from alembic import command
from recup.aids.openfisca import OpenFiscaClient
from recup.config import Settings
from recup.db.session import make_engine, make_sessionmaker
from recup.email.sender import MemoryEmailSender
from recup.geo.client import GeoClient
from recup.main import create_app

BACKEND_DIR = Path(__file__).resolve().parent.parent
TEST_DATABASE_URL = os.environ.get(
    "RECUP_TEST_DATABASE_URL", "postgresql://recup:recup@localhost:5432/recup_test"
)
TABLES = [
    "trips",
    "extractions",
    "inbound_emails",
    "inbound_addresses",
    "consents",
    "aid_simulations",
    "profiles",
    "refresh_tokens",
    "login_codes",
    "users",
    "procrastinate_jobs",
]


@pytest.fixture(scope="session")
def settings() -> Settings:
    return Settings(
        environment="test",
        database_url=TEST_DATABASE_URL,
        email_backend="memory",
        sentry_dsn=None,
        jwt_secret="secret-de-test-" + "x" * 32,
        hash_key="cle-de-test-" + "y" * 32,
        inbound_address_template="recup.test+{token}@gmail.com",
        inbound_trusted_authserv_id="mx.google.com",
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


class FakeService:
    """Imitation d'un service HTTP externe (OpenFisca, geo.api.gouv.fr).

    Les tests de l'API ne dépendent ainsi ni du réseau ni d'OpenFisca : on
    décide de la réponse (``reply``) et on peut relire les requêtes reçues.
    """

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.status_code = 200
        self.reply: Any = {}
        self.headers: dict[str, str] = {}
        # Pour une réponse qui dépend de la requête : une fonction requête -> JSON.
        self.reply_for: Callable[[httpx.Request], Any] | None = None

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        body = self.reply_for(request) if self.reply_for else self.reply
        return httpx.Response(self.status_code, json=body, headers=self.headers)


@pytest.fixture
def fake_openfisca() -> FakeService:
    return FakeService()


@pytest.fixture
def fake_geo() -> FakeService:
    return FakeService()


@pytest.fixture
async def client(
    settings: Settings, fake_openfisca: FakeService, fake_geo: FakeService
) -> AsyncIterator[AsyncClient]:
    app = create_app(settings)
    app.state.openfisca = OpenFiscaClient(
        "http://openfisca", timeout=5, transport=httpx.MockTransport(fake_openfisca.handler)
    )
    app.state.geo = GeoClient("http://geo", transport=httpx.MockTransport(fake_geo.handler))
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
