"""Routes HTTP de la connexion. Toute la logique est dans ``service.py``."""

from fastapi import APIRouter, Response, status

from recup.auth import service
from recup.auth.schemas import (
    RefreshIn,
    RequestCodeIn,
    RequestCodeOut,
    TokensOut,
    VerifyCodeIn,
    VerifyCodeOut,
)
from recup.core.deps import EmailSenderDep, SessionDep, SettingsDep
from recup.users.service import user_out

router = APIRouter(prefix="/auth", tags=["connexion"])


@router.post("/code", status_code=status.HTTP_202_ACCEPTED)
async def request_code(
    body: RequestCodeIn, session: SessionDep, settings: SettingsDep, sender: EmailSenderDep
) -> RequestCodeOut:
    """Envoie un code à 6 chiffres par email. Réponse identique que le compte existe ou non."""
    await service.request_login_code(session, settings, sender, body.email)
    return RequestCodeOut(expires_in_seconds=settings.login_code_minutes * 60)


@router.post("/verify")
async def verify_code(body: VerifyCodeIn, session: SessionDep, settings: SettingsDep) -> VerifyCodeOut:
    """Vérifie le code ; crée le compte à la première connexion."""
    result = await service.verify_login_code(session, settings, body.email, body.code, body.device_label)
    return VerifyCodeOut(
        access_token=result.tokens.access_token,
        refresh_token=result.tokens.refresh_token,
        expires_in_seconds=settings.access_token_minutes * 60,
        user=await user_out(session, result.user),
        is_new_user=result.is_new_user,
    )


@router.post("/refresh")
async def refresh(body: RefreshIn, session: SessionDep, settings: SettingsDep) -> TokensOut:
    tokens = await service.refresh_tokens(session, settings, body.refresh_token)
    return TokensOut(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        expires_in_seconds=settings.access_token_minutes * 60,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(body: RefreshIn, session: SessionDep) -> Response:
    await service.logout(session, body.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
