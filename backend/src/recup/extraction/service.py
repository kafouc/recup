"""Choisir les emails à lire, les lire, enregistrer le résultat.

Le modèle peut mettre de quelques secondes à une minute par email sur un
ordinateur sans carte graphique. On ne garde donc jamais une transaction
ouverte pendant la lecture :
1. une courte transaction pour déchiffrer l'email ;
2. la lecture, hors transaction ;
3. une courte transaction pour enregistrer la fiche.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from recup.config import Settings
from recup.consents.service import has_consent
from recup.core.crypto import FieldCipher
from recup.db.base import utcnow
from recup.extraction.models import Extraction, fields_aad
from recup.extraction.pipeline import PipelineResult, run
from recup.extraction.providers import Extractor
from recup.extraction.schemas import FICHES, SCHEMA_VERSION
from recup.inbound.ingest import raw_aad
from recup.inbound.models import InboundEmail
from recup.inbound.parsing import parse_email

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
RETRY_AFTER = timedelta(minutes=10)


async def pending_email_ids(session: AsyncSession, limit: int) -> list[uuid.UUID]:
    """Emails reconnus, encore lisibles (brut pas effacé), jamais lus ou en
    échec depuis plus de 10 minutes (3 essais au plus). Les plus anciens
    d'abord : leur brut sera effacé en premier."""
    retry_before = utcnow() - RETRY_AFTER
    rows = await session.scalars(
        select(InboundEmail.id)
        .outerjoin(Extraction, Extraction.inbound_email_id == InboundEmail.id)
        .where(
            InboundEmail.status == "analyse",
            InboundEmail.kind.in_(list(FICHES)),
            InboundEmail.raw.is_not(None),
            or_(
                Extraction.id.is_(None),
                (Extraction.status == "echec")
                # Fiche déjà vérifiée par l'utilisateur : plus rien à lire.
                & Extraction.confirmed_at.is_(None)
                & (Extraction.attempts < MAX_ATTEMPTS)
                & (Extraction.updated_at < retry_before),
            ),
        )
        .order_by(InboundEmail.received_at)
        .limit(limit)
    )
    return list(rows)


@dataclass
class _ToRead:
    user_id: uuid.UUID
    kind: str
    text: str
    received_on: date


async def _load(session: AsyncSession, cipher: FieldCipher, email_id: uuid.UUID) -> _ToRead | None:
    email = await session.get(InboundEmail, email_id)
    if email is None or email.raw is None or email.kind not in FICHES:
        return None
    # L'accord a pu être retiré entre-temps (les emails sont alors effacés,
    # mais on revérifie : ne jamais lire sans accord).
    if not await has_consent(session, email.user_id, "traitement_emails"):
        return None
    raw = cipher.decrypt_bytes(email.raw, associated_data=raw_aad(email))
    return _ToRead(email.user_id, email.kind, parse_email(raw).text, email.received_at.date())


async def _save(
    session: AsyncSession,
    cipher: FieldCipher,
    email_id: uuid.UUID,
    to_read: _ToRead,
    extractor_name: str,
    result: PipelineResult,
) -> None:
    # L'email a pu être supprimé pendant la lecture : on n'enregistre rien.
    if await session.get(InboundEmail, email_id) is None:
        return
    extraction = await session.scalar(select(Extraction).where(Extraction.inbound_email_id == email_id))
    if extraction is not None and extraction.confirmed_at is not None:
        return  # l'utilisateur a rempli la fiche pendant la lecture : c'est lui qui a raison
    if extraction is None:
        extraction = Extraction(
            id=uuid.uuid4(), inbound_email_id=email_id, user_id=to_read.user_id, attempts=0
        )
        session.add(extraction)
    extraction.attempts += 1
    extraction.status = result.status
    extraction.kind = to_read.kind
    extraction.extractor = extractor_name
    extraction.schema_version = SCHEMA_VERSION
    extraction.dropped_count = len(result.dropped) + len(result.invalid)
    extraction.truncated = result.truncated
    extraction.error = result.error
    extraction.updated_at = utcnow()
    extraction.fields = (
        cipher.encrypt_json(result.fields, associated_data=fields_aad(extraction)) if result.fields else None
    )


async def extract_pending(
    sessionmaker: async_sessionmaker[AsyncSession], settings: Settings, extractor: Extractor
) -> dict[str, int]:
    """Lit un lot d'emails en attente. Renvoie le nombre de chaque résultat."""
    cipher = FieldCipher(settings.data_encryption_key)
    async with sessionmaker() as session:
        email_ids = await pending_email_ids(session, settings.extraction_batch_size)
    counts: dict[str, int] = {}
    for email_id in email_ids:
        async with sessionmaker() as session, session.begin():
            to_read = await _load(session, cipher, email_id)
        if to_read is None:
            continue
        result = await run(
            extractor,
            to_read.kind,
            to_read.text,
            to_read.received_on,
            max_chars=settings.extraction_max_chars,
        )
        async with sessionmaker() as session, session.begin():
            await _save(session, cipher, email_id, to_read, extractor.name, result)
        counts[result.status] = counts.get(result.status, 0) + 1
        # Seulement des identifiants et des codes : jamais le contenu.
        logger.info(
            "Extraction %s (%s, %s valeurs retirées, %s mal formées%s) : %s",
            result.status,
            to_read.kind,
            len(result.dropped),
            len(result.invalid),
            f", erreur {result.error}" if result.error else "",
            email_id,
        )
    return counts
