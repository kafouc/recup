from sqlalchemy.ext.asyncio import AsyncSession

from recup.profiles.service import has_profile
from recup.users.models import User
from recup.users.schemas import UserOut


async def user_out(session: AsyncSession, user: User) -> UserOut:
    """Construit la réponse "compte", avec l'info "profil rempli ou non".

    L'app mobile s'en sert pour décider où aller après la connexion :
    questionnaire si le profil manque, accueil sinon.
    """
    out = UserOut.model_validate(user)
    out.has_profile = await has_profile(session, user.id)
    return out
