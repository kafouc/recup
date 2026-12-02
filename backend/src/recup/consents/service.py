"""Donner, retirer et vérifier un consentement."""

import uuid
from typing import Literal

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from recup.consents.models import Consent
from recup.core.errors import AppError
from recup.db.base import utcnow

Purpose = Literal["traitement_emails"]

# Version du texte que l'app doit afficher pour chaque finalité. Changer le
# texte = changer la version ici ET dans l'app ; les anciens accords ne
# comptent alors plus (has_consent renvoie False), l'app redemande.
CURRENT_TEXT_VERSIONS: dict[str, str] = {"traitement_emails": "2026-12-test"}


class ConsentOutdated(AppError):
    status_code = 409
    code = "consent_outdated"
    message = "Le texte accepté n'est plus le texte en vigueur : mets l'app à jour."


class ConsentRequired(AppError):
    status_code = 403
    code = "consent_required"
    message = "Ton accord est nécessaire pour cette fonctionnalité."


async def active_consent(session: AsyncSession, user_id: uuid.UUID, purpose: str) -> Consent | None:
    """L'accord en cours pour cette finalité et le texte actuel, s'il existe."""
    return await session.scalar(
        select(Consent)
        .where(
            Consent.user_id == user_id,
            Consent.purpose == purpose,
            Consent.text_version == CURRENT_TEXT_VERSIONS[purpose],
            Consent.revoked_at.is_(None),
        )
        .order_by(Consent.granted_at.desc())
        .limit(1)
    )


async def has_consent(session: AsyncSession, user_id: uuid.UUID, purpose: str) -> bool:
    return await active_consent(session, user_id, purpose) is not None


async def require_consent(session: AsyncSession, user_id: uuid.UUID, purpose: str) -> None:
    if not await has_consent(session, user_id, purpose):
        raise ConsentRequired()


async def grant(session: AsyncSession, user_id: uuid.UUID, purpose: str, text_version: str) -> Consent:
    if text_version != CURRENT_TEXT_VERSIONS[purpose]:
        raise ConsentOutdated()
    existing = await active_consent(session, user_id, purpose)
    if existing is not None:
        return existing  # déjà accordé : rien à faire (requête rejouée)
    consent = Consent(user_id=user_id, purpose=purpose, text_version=text_version, granted_at=utcnow())
    session.add(consent)
    await session.flush()
    return consent


async def revoke(session: AsyncSession, user_id: uuid.UUID, purpose: str) -> None:
    """Retire l'accord (toutes versions). Les conséquences (effacer les
    données liées) sont gérées par le module concerné."""
    await session.execute(
        update(Consent)
        .where(Consent.user_id == user_id, Consent.purpose == purpose, Consent.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )
