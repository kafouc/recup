from fastapi import APIRouter

from recup.aids import service
from recup.aids.schemas import SimulationOut
from recup.core.deps import CipherDep, CurrentUser, OpenFiscaDep, SessionDep
from recup.core.errors import AppError

router = APIRouter(prefix="/me/aids", tags=["aides"])


class NoSimulation(AppError):
    status_code = 404
    code = "no_simulation"
    message = "Aucune simulation pour l'instant."


@router.post("/simulate")
async def simulate(
    user: CurrentUser, session: SessionDep, cipher: CipherDep, engine: OpenFiscaDep
) -> SimulationOut:
    """Calcule les aides à partir du profil enregistré et garde le résultat."""
    return await service.simulate(session, cipher, engine, user.id)


@router.get("/latest")
async def read_latest(user: CurrentUser, session: SessionDep, cipher: CipherDep) -> SimulationOut:
    """La dernière simulation, sans recalculer (affichage de l'accueil)."""
    result = await service.latest(session, cipher, user.id)
    if result is None:
        raise NoSimulation()
    return result
