from fastapi import APIRouter

from recup.core.deps import CipherDep, CurrentUser, SessionDep
from recup.core.errors import AppError
from recup.profiles import service
from recup.profiles.schemas import ProfileIn, ProfileOut

router = APIRouter(prefix="/me/profile", tags=["profil"])


class ProfileNotFound(AppError):
    status_code = 404
    code = "profile_not_found"
    message = "Aucun profil enregistré."


# Sécurité : aucune route ne prend d'identifiant d'utilisateur en paramètre.
# On lit et on écrit toujours le profil de la personne connectée
# (``user.id`` vient du jeton). Impossible donc de lire le profil d'un autre
# en changeant un numéro dans l'URL (faille appelée "IDOR").


@router.get("")
async def read_profile(user: CurrentUser, session: SessionDep, cipher: CipherDep) -> ProfileOut:
    profile = await service.get_profile(session, cipher, user.id)
    if profile is None:
        raise ProfileNotFound()
    return profile


@router.put("")
async def write_profile(
    body: ProfileIn, user: CurrentUser, session: SessionDep, cipher: CipherDep
) -> ProfileOut:
    """Crée ou remplace le profil. Les réponses sont chiffrées en base."""
    return await service.save_profile(session, cipher, user.id, body)
