"""Connexion à PostgreSQL.

On utilise SQLAlchemy en mode asynchrone : pendant qu'une requête attend la
base de données, le serveur peut traiter d'autres requêtes.

Le moteur (``AsyncEngine``) garde un "pool" de connexions ouvertes. On en crée
un seul par processus : un dans l'API (au démarrage, voir ``main.py``) et un
dans le worker.
"""

from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from recup.config import Settings


def make_engine(settings: Settings) -> AsyncEngine:
    return create_async_engine(
        settings.sqlalchemy_url,
        # Vérifie qu'une connexion du pool est encore vivante avant de s'en
        # servir (utile si la base a redémarré pendant la nuit).
        pool_pre_ping=True,
    )


def make_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    # expire_on_commit=False : après un commit, les objets restent lisibles
    # sans relancer de requête (pratique pour construire la réponse HTTP).
    return async_sessionmaker(engine, expire_on_commit=False)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Dépendance FastAPI : fournit une session par requête HTTP.

    La transaction est validée (commit) si la route se termine sans erreur,
    et annulée (rollback) sinon. Les routes n'ont donc jamais à appeler
    ``commit()`` elles-mêmes.
    """
    sessionmaker: async_sessionmaker[AsyncSession] = request.app.state.sessionmaker
    async with sessionmaker() as session:
        try:
            yield session
            await session.commit()
        except BaseException:
            await session.rollback()
            raise
