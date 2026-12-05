"""Ce que l'utilisateur fait avec ses emails transférés : voir son adresse,
la régénérer, lister ses emails, vérifier la fiche d'un email, en
supprimer, tout arrêter."""

import uuid
from typing import Any

from pydantic import ValidationError
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from recup.config import Settings
from recup.consents import service as consents
from recup.core.crypto import FieldCipher
from recup.core.errors import AppError
from recup.db.base import utcnow
from recup.extraction.evaluate import compare
from recup.extraction.models import Extraction, confirmed_aad, fields_aad
from recup.extraction.schemas import FICHES, SCHEMA_VERSION
from recup.inbound.address import address_for, generate_token
from recup.inbound.ingest import details_aad
from recup.inbound.models import InboundAddress, InboundEmail
from recup.inbound.schemas import ExtractionOut, InboundEmailOut, InboxOut
from recup.trains import service as trains

PURPOSE = "traitement_emails"
LIST_LIMIT = 100


class InboundEmailNotFound(AppError):
    status_code = 404
    code = "inbound_email_not_found"
    message = "Email introuvable."


class NoFicheForEmail(AppError):
    status_code = 409
    code = "no_fiche_for_email"
    message = "Cet email n'a pas de fiche à vérifier (refusé, ou type non pris en charge)."


class InvalidFiche(AppError):
    status_code = 422
    code = "invalid_fiche"
    message = "Fiche invalide."


async def _get_or_create_address(session: AsyncSession, user_id: uuid.UUID) -> InboundAddress:
    address = await session.get(InboundAddress, user_id)
    if address is None:
        address = InboundAddress(user_id=user_id, token=generate_token(), created_at=utcnow())
        session.add(address)
        await session.flush()
    return address


def _extraction_out(cipher: FieldCipher, extraction: Extraction | None) -> ExtractionOut | None:
    if extraction is None:
        return None
    if extraction.confirmed_fields is not None:
        # Vérifiée par l'utilisateur : c'est sa version qu'on montre.
        return ExtractionOut(
            status=extraction.status,
            fields=cipher.decrypt_json(
                extraction.confirmed_fields, associated_data=confirmed_aad(extraction)
            ),
            extractor=extraction.extractor,
            confirmed=True,
        )
    if extraction.status == "echec":
        return None  # un échec est retenté : rien à montrer pour l'instant
    return ExtractionOut(
        status=extraction.status, fields=_ai_fields(cipher, extraction), extractor=extraction.extractor
    )


def _ai_fields(cipher: FieldCipher, extraction: Extraction) -> dict[str, Any] | None:
    if extraction.fields is None:
        return None
    fields: dict[str, Any] = cipher.decrypt_json(extraction.fields, associated_data=fields_aad(extraction))
    return fields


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


async def confirm_fiche(
    session: AsyncSession,
    cipher: FieldCipher,
    user_id: uuid.UUID,
    email_id: uuid.UUID,
    fields: dict[str, Any],
) -> InboundEmailOut:
    """L'utilisateur vérifie (et corrige) la fiche d'un email.

    Ce qu'il envoie remplace ce que l'IA a lu, sans contrôle anti-invention :
    c'est lui la source. On vérifie seulement le format, avec la même fiche
    que l'IA. La version de l'IA est gardée à part pour mesurer sa qualité.
    Il peut confirmer plusieurs fois (corriger une erreur de saisie).
    """
    await consents.require_consent(session, user_id, PURPOSE)
    email = await session.scalar(
        select(InboundEmail).where(InboundEmail.id == email_id, InboundEmail.user_id == user_id)
    )
    if email is None:
        raise InboundEmailNotFound()
    if email.status != "analyse" or email.kind not in FICHES:
        raise NoFicheForEmail()
    try:
        fiche = FICHES[email.kind].model_validate(fields)
    except ValidationError as exc:
        # Seulement les champs en cause, jamais les valeurs envoyées.
        paths = sorted({".".join(str(p) for p in error["loc"]) for error in exc.errors()})
        raise InvalidFiche(f"Fiche invalide : {', '.join(paths)}") from None
    confirmed = fiche.model_dump(mode="json")

    extraction = await session.scalar(select(Extraction).where(Extraction.inbound_email_id == email.id))
    if extraction is None:  # l'IA ne l'a pas (encore) lu : fiche remplie à la main
        extraction = Extraction(
            id=uuid.uuid4(),
            inbound_email_id=email.id,
            user_id=user_id,
            status="non_lu",
            kind=email.kind,
            extractor="utilisateur",
            schema_version=SCHEMA_VERSION,
            dropped_count=0,
            truncated=False,
            attempts=0,
        )
        session.add(extraction)
    # Nombre de valeurs que l'utilisateur a changées par rapport à l'IA
    # (ajoutées, corrigées ou effacées) : la mesure de qualité sur du réel.
    verdicts, _ = compare(_ai_fields(cipher, extraction) or {}, confirmed)
    extraction.corrected_count = sum(1 for verdict in verdicts.values() if verdict != "juste")
    extraction.confirmed_fields = cipher.encrypt_json(confirmed, associated_data=confirmed_aad(extraction))
    extraction.confirmed_at = utcnow()
    extraction.updated_at = utcnow()
    await session.flush()
    # Réservation de train ou avis de retard : le trajet apparaît (ou se met
    # à jour) dans « Trains », avec ce que la compagnie doit.
    await trains.sync_from_fiche(
        session,
        cipher,
        user_id=user_id,
        extraction_id=extraction.id,
        kind=email.kind,
        merchant=email.merchant,
        fields=confirmed,
    )
    return _email_out(cipher, email, extraction)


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
