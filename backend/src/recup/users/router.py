from fastapi import APIRouter

from recup.core.deps import CurrentUser, SessionDep
from recup.users.schemas import UserOut
from recup.users.service import user_out

router = APIRouter(prefix="/me", tags=["compte"])


@router.get("")
async def read_me(user: CurrentUser, session: SessionDep) -> UserOut:
    """Le compte de la personne connectée."""
    return await user_out(session, user)
