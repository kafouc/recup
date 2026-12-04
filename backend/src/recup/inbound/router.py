import uuid

from fastapi import APIRouter, Response, status

from recup.core.deps import CipherDep, CurrentUser, SessionDep, SettingsDep
from recup.inbound import service
from recup.inbound.schemas import AddressOut, FicheIn, InboundEmailOut, InboxOut

router = APIRouter(prefix="/me/inbox", tags=["emails transférés"])


@router.get("")
async def read_inbox(
    user: CurrentUser, session: SessionDep, settings: SettingsDep, cipher: CipherDep
) -> InboxOut:
    """Ton adresse de transfert et les emails reçus. Nécessite l'accord « traitement_emails »."""
    return await service.inbox(session, settings, cipher, user.id)


@router.post("/address/regenerate")
async def regenerate_address(user: CurrentUser, session: SessionDep, settings: SettingsDep) -> AddressOut:
    """Nouvelle adresse ; l'ancienne ne fonctionne plus."""
    return AddressOut(address=await service.regenerate_address(session, settings, user.id))


@router.delete("/emails/{email_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_email(email_id: uuid.UUID, user: CurrentUser, session: SessionDep) -> Response:
    await service.delete_email(session, user.id, email_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/emails/{email_id}/fiche")
async def confirm_fiche(
    email_id: uuid.UUID, body: FicheIn, user: CurrentUser, session: SessionDep, cipher: CipherDep
) -> InboundEmailOut:
    """Tu vérifies ce qui a été lu dans l'email (et tu corriges si besoin).
    Seule une fiche vérifiée servira à une démarche."""
    return await service.confirm_fiche(session, cipher, user.id, email_id, body.fields)
