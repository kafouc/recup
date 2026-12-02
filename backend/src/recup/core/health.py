"""Routes de santé, appelées par l'hébergeur (pas par l'app).

- ``/health`` : "le processus répond". Si non, l'hébergeur le redémarre.
- ``/health/ready`` : "le processus peut servir des requêtes" (la base
  répond). Si non, l'hébergeur ne lui envoie pas de trafic.
"""

from fastapi import APIRouter
from sqlalchemy import text

from recup.core.deps import SessionDep

router = APIRouter(tags=["santé"])


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready")
async def ready(session: SessionDep) -> dict[str, str]:
    await session.execute(text("SELECT 1"))
    return {"status": "ok"}
