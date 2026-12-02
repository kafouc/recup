from fastapi import APIRouter

from recup.core.deps import CurrentUser
from recup.users.schemas import UserOut

router = APIRouter(prefix="/me", tags=["compte"])


@router.get("")
async def read_me(user: CurrentUser) -> UserOut:
    """Le compte de la personne connectée."""
    return UserOut.model_validate(user)
