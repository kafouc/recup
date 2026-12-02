"""Tâches de fond liées à la connexion."""

import logging
from datetime import timedelta

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from recup.auth.models import LoginCode, RefreshToken
from recup.db.base import utcnow
from recup.worker import app, get_worker_sessionmaker

logger = logging.getLogger(__name__)


async def purge_expired_auth_data(session: AsyncSession) -> tuple[int, int]:
    """Supprime les codes et jetons expirés depuis plus d'un jour.

    Minimisation des données (RGPD) : ce qui ne sert plus n'est pas gardé.
    Le délai d'un jour laisse le temps d'enquêter sur un incident récent.
    Renvoie (codes supprimés, jetons supprimés).
    """
    limit = utcnow() - timedelta(days=1)
    codes = await session.execute(delete(LoginCode).where(LoginCode.expires_at < limit))
    tokens = await session.execute(delete(RefreshToken).where(RefreshToken.expires_at < limit))
    return codes.rowcount, tokens.rowcount  # type: ignore[attr-defined]


# Tous les jours à 3 h 17, heure de Paris (minute "au hasard" pour éviter
# l'heure pile, où tout le monde lance ses tâches).
@app.periodic(cron="17 3 * * *", periodic_id="purge_expired_auth_data", tzinfo="Europe/Paris")
@app.task(name="auth.purge_expired_auth_data", queueing_lock="purge_expired_auth_data")
async def purge_expired_auth_data_task(timestamp: int) -> None:
    async with get_worker_sessionmaker()() as session, session.begin():
        codes, tokens = await purge_expired_auth_data(session)
    logger.info("Purge : %s codes et %s jetons supprimés", codes, tokens)
