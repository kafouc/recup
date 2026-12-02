"""Dépendances FastAPI partagées.

Une "dépendance" est une fonction que FastAPI appelle avant la route et dont
il passe le résultat en paramètre. Exemple :

    @router.get("/me")
    async def me(user: CurrentUser) -> UserOut: ...

FastAPI exécute ``get_current_user`` ; si le jeton est absent ou faux, la
route n'est jamais appelée et le client reçoit un 401.
"""

from datetime import timedelta
from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from recup.aids.openfisca import OpenFiscaClient
from recup.auth.security import decode_access_token
from recup.config import Settings
from recup.core.crypto import FieldCipher
from recup.core.errors import InvalidToken, NotAuthenticated
from recup.db.base import utcnow
from recup.db.session import get_session
from recup.email.sender import EmailSender
from recup.geo.client import GeoClient
from recup.users.models import User


def get_app_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


def get_email_sender(request: Request) -> EmailSender:
    sender: EmailSender = request.app.state.email_sender
    return sender


def get_cipher(request: Request) -> FieldCipher:
    cipher: FieldCipher = request.app.state.cipher
    return cipher


def get_openfisca(request: Request) -> OpenFiscaClient:
    client: OpenFiscaClient = request.app.state.openfisca
    return client


def get_geo(request: Request) -> GeoClient:
    client: GeoClient = request.app.state.geo
    return client


SessionDep = Annotated[AsyncSession, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_app_settings)]
EmailSenderDep = Annotated[EmailSender, Depends(get_email_sender)]
CipherDep = Annotated[FieldCipher, Depends(get_cipher)]
OpenFiscaDep = Annotated[OpenFiscaClient, Depends(get_openfisca)]
GeoDep = Annotated[GeoClient, Depends(get_geo)]

# auto_error=False : on gère nous-mêmes l'absence d'en-tête, pour renvoyer
# notre format d'erreur habituel.
_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    session: SessionDep,
    settings: SettingsDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise NotAuthenticated()
    try:
        user_id = decode_access_token(settings, credentials.credentials)
    except jwt.InvalidTokenError as exc:
        raise InvalidToken() from exc

    user = await session.get(User, user_id)
    if user is None:  # compte supprimé alors que le jeton était encore valide
        raise InvalidToken()

    # On met à jour "vu pour la dernière fois" au plus une fois par heure,
    # pour ne pas écrire en base à chaque requête.
    now = utcnow()
    if user.last_seen_at is None or now - user.last_seen_at > timedelta(hours=1):
        user.last_seen_at = now
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
