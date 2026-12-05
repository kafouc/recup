"""Point d'entrée de l'API.

Lancement en local :

    uv run uvicorn recup.main:create_app --factory --reload

``--factory`` dit à uvicorn d'appeler ``create_app()`` pour obtenir l'application.

``create_app`` construit une application complète à partir d'une
configuration. Les tests l'appellent avec leur propre configuration (base
de test, emails en mémoire) : aucun état global caché.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from recup.aids.openfisca import OpenFiscaClient
from recup.aids.router import router as aids_router
from recup.auth.router import router as auth_router
from recup.config import Settings, get_settings
from recup.consents.router import router as consents_router
from recup.core.crypto import FieldCipher
from recup.core.errors import install_error_handlers
from recup.core.health import router as health_router
from recup.core.observability import configure_logging, configure_sentry
from recup.db.session import make_engine, make_sessionmaker
from recup.email.sender import make_email_sender
from recup.geo.client import GeoClient
from recup.geo.router import router as geo_router
from recup.inbound.router import router as inbound_router
from recup.profiles.router import router as profiles_router
from recup.trains.router import router as trains_router
from recup.users.router import router as users_router


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings)
    configure_sentry(settings)

    # Le moteur ne se connecte pas tout de suite : la première connexion a
    # lieu à la première requête qui en a besoin.
    engine = make_engine(settings)
    # Clients HTTP partagés : un seul par processus, qui réutilise ses
    # connexions (bien plus rapide que d'en ouvrir une par requête).
    openfisca = OpenFiscaClient(settings.openfisca_url, timeout=settings.openfisca_timeout_seconds)
    geo = GeoClient(settings.geo_api_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        # À l'arrêt du serveur, on ferme proprement connexions et clients.
        await openfisca.aclose()
        await geo.aclose()
        await engine.dispose()

    app = FastAPI(
        title="Récup API",
        version="0.1.0",
        lifespan=lifespan,
        # La documentation interactive (/docs) n'est pas exposée en production.
        docs_url=None if settings.environment == "production" else "/docs",
        redoc_url=None,
        openapi_url=None if settings.environment == "production" else "/openapi.json",
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.sessionmaker = make_sessionmaker(engine)
    app.state.email_sender = make_email_sender(settings)
    app.state.cipher = FieldCipher(settings.data_encryption_key)
    app.state.openfisca = openfisca
    app.state.geo = geo

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["*"],
            allow_headers=["Authorization", "Content-Type"],
        )

    install_error_handlers(app)
    app.include_router(health_router)
    # Toutes les routes métier sont versionnées : si un jour le format change
    # de façon incompatible, /v2 cohabitera avec /v1 le temps que les
    # anciennes versions de l'app disparaissent.
    app.include_router(auth_router, prefix="/v1")
    app.include_router(users_router, prefix="/v1")
    app.include_router(profiles_router, prefix="/v1")
    app.include_router(aids_router, prefix="/v1")
    app.include_router(geo_router, prefix="/v1")
    app.include_router(consents_router, prefix="/v1")
    app.include_router(inbound_router, prefix="/v1")
    app.include_router(trains_router, prefix="/v1")
    return app
