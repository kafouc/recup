"""Ce que l'utilisateur fait avec ses emails transférés : voir son adresse,
la régénérer, lister ses emails, en supprimer, tout arrêter."""

import uuid
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from recup.config import Settings
from recup.consents import service as consents
from recup.core.crypto import FieldCipher
from recup.core.errors import AppError
from recup.db.base import utcnow
from recup.extraction.models import Extraction, fields_aad
from recup.inbound.address import address_for, generate_token
from recup.inbound.ingest import details_aad
from recup.inbound.models import InboundAddress, InboundEmail
from recup.inbound.schemas import ExtractionOut, InboundEmailOut, InboxOut

PURPOSE = "traitement_emails"
LIST_LIMIT = 100


class InboundEmailNotFound(AppError):
    status_code = 404
    code = "inbound_email_not_found"
    message = "Email introuvable."


async def _get_or_create_address(session: AsyncSession, user_id: uuid.UUID) -> InboundAddress:
    address = await session.get(InboundAddress, user_id)
    if address is None:
        address = InboundAddress(user_id=user_id, token=generate_token(), created_at=utcnow())
        session.add(address)
        await session.flush()
    return address


def _extraction_out(cipher: FieldCipher, extraction: Extraction | None) -> ExtractionOut | None:
    if extraction is None or extraction.status == "echec":
        return None  # un échec est retenté : rien à montrer pour l'instant
    fields = (
        cipher.decrypt_json(extraction.fields, associated_data=fields_aad(extraction))
        if extraction.fields
        else None
    )
    return ExtractionOut(status=extraction.status, fields=fields, extractor=extraction.extractor)


def _email_out(
    cipher: FieldCipher, email: InboundEmail, extraction: Extraction | None = None
) -> InboundEmailOut:
    details: dict[str, Any] = (
        cipher.decrypt_json(email.details, associated_data=details_aad(email)) if email.details else {}
    )
    return InboundEmailOut(
        id=email.id,
        received_at=email.received_at,
        status=email.status,
        rejection_reason=email.rejection_reason,
        forwarding_mode=email.forwarding_mode,
        kind=email.kind,
        merchant=email.merchant,
        subject=details.get("subject"),
        confirmation_code=details.get("confirmation_code"),
        extraction=_extraction_out(cipher, extraction),
    )


async def inbox(
    session: AsyncSession, settings: Settings, cipher: FieldCipher, user_id: uuid.UUID
) -> InboxOut:
    """L'adresse de transfert (créée au premier appel) et les derniers emails reçus."""
    await consents.require_consent(session, user_id, PURPOSE)
    address = await _get_or_create_address(session, user_id)
    emails = list(
        await session.scalars(
            select(InboundEmail)
            .where(InboundEmail.user_id == user_id)
            .order_by(InboundEmail.received_at.desc())
            .limit(LIST_LIMIT)
        )
    )
    # Une seule requête pour toutes les fiches (pas une par email).
    extractions = {
        e.inbound_email_id: e
        for e in await session.scalars(
            select(Extraction).where(Extraction.inbound_email_id.in_([email.id for email in emails]))
        )
    }
    return InboxOut(
        address=address_for(settings.inbound_address_template, address.token),
        emails=[_email_out(cipher, email, extractions.get(email.id)) for email in emails],
    )


async def regenerate_address(session: AsyncSession, settings: Settings, user_id: uuid.UUID) -> str:
    """Nouveau code : l'ancienne adresse cesse aussitôt de fonctionner."""
    await consents.require_consent(session, user_id, PURPOSE)
    address = await _get_or_create_address(session, user_id)
    for _ in range(3):  # collision quasi impossible, mais on ne plante pas pour autant
        token = generate_token()
        try:
            async with session.begin_nested():
                await session.execute(
                    update(InboundAddress)
                    .where(InboundAddress.user_id == user_id)
                    .values(token=token, created_at=utcnow())
                )
            break
        except IntegrityError:
            continue
    await session.refresh(address)
    return address_for(settings.inbound_address_template, address.token)


async def delete_email(session: AsyncSession, user_id: uuid.UUID, email_id: uuid.UUID) -> None:
    # Le filtre sur user_id empêche de supprimer l'email de quelqu'un d'autre.
    result = await session.execute(
        delete(InboundEmail).where(InboundEmail.id == email_id, InboundEmail.user_id == user_id)
    )
    if result.rowcount == 0:  # type: ignore[attr-defined]
        raise InboundEmailNotFound()


async def stop_forwarding(session: AsyncSession, user_id: uuid.UUID) -> None:
    """Retrait de l'accord : adresse désactivée, tous les emails reçus effacés."""
    await consents.revoke(session, user_id, PURPOSE)
    await session.execute(delete(InboundAddress).where(InboundAddress.user_id == user_id))
    await session.execute(delete(InboundEmail).where(InboundEmail.user_id == user_id))


async def purge_expired_raw(session: AsyncSession) -> int:
    """Efface le contenu brut des emails dont le délai de conservation est passé."""
    result = await session.execute(
        update(InboundEmail)
        .where(InboundEmail.raw_purge_at < utcnow(), InboundEmail.raw.is_not(None))
        .values(raw=None)
    )
    return result.rowcount  # type: ignore[attr-defined,no-any-return]
