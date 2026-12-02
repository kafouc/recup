"""Routes des consentements.

Retirer l'accord « traitement_emails » déclenche l'effacement de l'adresse
de transfert et de tous les emails reçus : c'est le « tout arrêter » promis
à l'utilisateur.
"""

from datetime import datetime

from fastapi import APIRouter, Response, status
from pydantic import BaseModel

from recup.consents import service
from recup.consents.service import CURRENT_TEXT_VERSIONS, Purpose
from recup.core.deps import CurrentUser, SessionDep
from recup.inbound.service import stop_forwarding

router = APIRouter(prefix="/me/consents", tags=["consentements"])


class ConsentOut(BaseModel):
    purpose: str
    granted: bool
    granted_at: datetime | None
    # Version du texte que l'app doit afficher pour demander l'accord.
    current_text_version: str


class GrantIn(BaseModel):
    text_version: str


@router.get("")
async def list_consents(user: CurrentUser, session: SessionDep) -> list[ConsentOut]:
    out = []
    for purpose, version in CURRENT_TEXT_VERSIONS.items():
        consent = await service.active_consent(session, user.id, purpose)
        out.append(
            ConsentOut(
                purpose=purpose,
                granted=consent is not None,
                granted_at=consent.granted_at if consent else None,
                current_text_version=version,
            )
        )
    return out


@router.put("/{purpose}", status_code=status.HTTP_204_NO_CONTENT)
async def grant(purpose: Purpose, body: GrantIn, user: CurrentUser, session: SessionDep) -> Response:
    """Donne l'accord, pour la version du texte que l'utilisateur a lue."""
    await service.grant(session, user.id, purpose, body.text_version)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/{purpose}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke(purpose: Purpose, user: CurrentUser, session: SessionDep) -> Response:
    if purpose == "traitement_emails":
        await stop_forwarding(session, user.id)
    else:  # pragma: no cover - une seule finalité pour l'instant
        await service.revoke(session, user.id, purpose)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
