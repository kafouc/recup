from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel

from recup.core.deps import CurrentUser, GeoDep

router = APIRouter(prefix="/geo", tags=["communes"])


class CommuneOut(BaseModel):
    code: str
    name: str


@router.get("/communes")
async def search_communes(
    # L'utilisateur doit être connecté : on ne veut pas offrir un relais
    # anonyme vers l'API publique.
    _: CurrentUser,
    geo: GeoDep,
    code_postal: Annotated[str, Query(pattern=r"^\d{5}$")],
) -> list[CommuneOut]:
    """Communes correspondant à un code postal (liste vide si inconnu)."""
    communes = await geo.communes_for_postal_code(code_postal)
    return [CommuneOut(code=c.code, name=c.name) for c in communes]
