"""Recevoir un email : à qui est-il, peut-on lui faire confiance, qu'est-ce que c'est ?

C'est ici que se joue la sécurité de la fonctionnalité. Un email n'est
accepté que si **deux conditions** sont réunies :

1. Il arrive sur l'adresse personnelle d'un utilisateur (son code).
2. Il vient **vraiment** de cet utilisateur :
   - transfert manuel : ``From`` = l'adresse de connexion de l'utilisateur,
     et le serveur de réception confirme (SPF/DKIM/DMARC) que c'est vrai ;
   - transfert automatique : l'enveloppe, validée par SPF, est celle de la
     boîte de l'utilisateur, et l'email d'origine est authentique (DKIM du
     marchand) ;
   - exception : l'email de confirmation de Gmail (authentifié comme venant
     de google.com), dont on n'extrait que le code.

Pourquoi la condition 2 ? Sans elle, quelqu'un qui découvre ton adresse
pourrait t'envoyer de faux emails « SNCF » et fausser tes démarches.

Un email refusé est noté (pour que l'utilisateur comprenne pourquoi il
n'apparaît pas), mais **son contenu n'est pas gardé**.
"""

import hashlib
import hmac
import logging
import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from recup.config import Settings
from recup.consents.service import has_consent
from recup.core.crypto import FieldCipher
from recup.db.base import utcnow
from recup.inbound import auth_results
from recup.inbound.address import token_from_address
from recup.inbound.classify import GMAIL_FORWARDING_SENDER, classify, domain_of, gmail_confirmation_code
from recup.inbound.models import InboundAddress, InboundEmail
from recup.inbound.parsing import ParsedEmail, parse_email, recipient_headers
from recup.users.models import User

logger = logging.getLogger(__name__)

# Au-delà, les emails du jour sont ignorés (protection contre l'inondation).
MAX_EMAILS_PER_DAY = 200

Outcome = Literal["accepte", "refuse", "doublon", "adresse_inconnue", "limite_atteinte"]


@dataclass(frozen=True)
class IngestResult:
    outcome: Outcome
    email_id: uuid.UUID | None = None


def details_aad(email: InboundEmail) -> str:
    return f"inbound_email:details:{email.user_id}:{email.id}"


def raw_aad(email: InboundEmail) -> str:
    return f"inbound_email:raw:{email.user_id}:{email.id}"


def canonical_address(address: str) -> str:
    """Forme comparable d'une adresse : sans "+étiquette" et, chez Gmail, sans points.

    "Jean.Dupont+caf_=x@gmail.com" et "jeandupont@googlemail.com" désignent la
    même boîte : "jeandupont@gmail.com".
    """
    local, _, domain = address.strip().lower().rpartition("@")
    local = local.split("+", 1)[0]
    if domain in ("gmail.com", "googlemail.com"):
        local, domain = local.replace(".", ""), "gmail.com"
    return f"{local}@{domain}"


def find_token(settings: Settings, raw: bytes, hints: tuple[str, ...]) -> str | None:
    """Le code d'adresse du destinataire.

    On privilégie le **premier** ``Delivered-To`` : il est ajouté en dernier,
    par le serveur de réception, donc impossible à truquer par l'expéditeur.
    """
    delivered_to, others = recipient_headers(raw)
    candidates = [*hints, *delivered_to[:1]] if delivered_to else [*hints, *others]
    for address in candidates:
        token = token_from_address(settings.inbound_address_template, address)
        if token:
            return token
    return None


def _forwarding_mode(settings: Settings, parsed: ParsedEmail, user_email: str) -> str | None:
    """ "manuel", "automatique", "confirmation", ou None si l'expéditeur n'est pas fiable."""
    trusted = settings.inbound_trusted_authserv_id
    results = auth_results.parse(parsed.first_auth_results) if parsed.first_auth_results else None
    if results is not None and trusted is not None and results.authserv_id != trusted.lower():
        results = None  # en-tête écrit par un autre serveur : on l'ignore

    def verified(domain: str) -> bool:
        if trusted is None:
            # Développement uniquement (pas de Gmail pour authentifier). Hors dev,
            # config.py refuse déjà ce réglage avec IMAP ; ici, on refuse aussi
            # tout le reste (injection CLI, futur webhook) par prudence.
            return settings.environment == "dev"
        return results is not None and auth_results.domain_authenticated(results, domain)

    allowed = canonical_address(user_email)
    if not parsed.from_address:
        return None
    if parsed.from_address == GMAIL_FORWARDING_SENDER and verified("google.com"):
        return "confirmation"
    if canonical_address(parsed.from_address) == allowed and verified(domain_of(parsed.from_address)):
        return "manuel"
    # Transfert automatique : l'enveloppe validée par SPF est la boîte de l'utilisateur.
    if trusted is None:
        envelope = parsed.return_path
    else:
        envelope = auth_results.spf_envelope_sender(results) if results else None
    if envelope and canonical_address(envelope) == allowed and verified(domain_of(parsed.from_address)):
        return "automatique"
    return None


def _message_hash(settings: Settings, user_id: uuid.UUID, parsed_id: str | None, raw: bytes) -> bytes:
    identity = parsed_id or hashlib.sha256(raw).hexdigest()
    return hmac.new(settings.hash_key.encode(), f"{user_id}:{identity}".encode(), hashlib.sha256).digest()


async def ingest(
    session: AsyncSession,
    settings: Settings,
    cipher: FieldCipher,
    raw: bytes,
    *,
    recipient_hints: tuple[str, ...] = (),
) -> IngestResult:
    """Traite un email brut. L'appelant valide la transaction (commit)."""
    token = find_token(settings, raw, recipient_hints)
    address = (
        await session.scalar(select(InboundAddress).where(InboundAddress.token == token)) if token else None
    )
    if address is None:
        return IngestResult("adresse_inconnue")
    user = await session.get(User, address.user_id)
    if user is None or not await has_consent(session, user.id, "traitement_emails"):
        return IngestResult("adresse_inconnue")

    now = utcnow()
    received_today = await session.scalar(
        select(func.count())
        .select_from(InboundEmail)
        .where(InboundEmail.user_id == user.id, InboundEmail.received_at > now - timedelta(days=1))
    )
    if (received_today or 0) >= MAX_EMAILS_PER_DAY:
        return IngestResult("limite_atteinte")

    too_big = len(raw) > settings.inbound_max_bytes
    parsed = None if too_big else parse_email(raw)
    message_hash = _message_hash(settings, user.id, parsed.message_id if parsed else None, raw)
    duplicate = await session.scalar(
        select(InboundEmail.id).where(
            InboundEmail.user_id == user.id, InboundEmail.message_id_hash == message_hash
        )
    )
    if duplicate is not None:
        return IngestResult("doublon", duplicate)

    email = InboundEmail(id=uuid.uuid4(), user_id=user.id, received_at=now, message_id_hash=message_hash)
    mode = _forwarding_mode(settings, parsed, user.email) if parsed else None
    if parsed is None or mode is None:
        email.status = "refuse"
        email.rejection_reason = "trop_volumineux" if too_big else "expediteur_non_autorise"
        session.add(email)
        await session.flush()
        logger.info("Email entrant refusé (%s) : %s", email.rejection_reason, email.id)
        return IngestResult("refuse", email.id)

    details: dict[str, object] = {"attachments": len(parsed.attachments)}
    if mode == "confirmation":
        email.kind, email.merchant = "confirmation_transfert", "Gmail"
        details["confirmation_code"] = gmail_confirmation_code(parsed.text)
        details["subject"] = parsed.subject
    else:
        # Transfert manuel : on classe d'après l'email d'origine recopié dans le corps.
        sender = parsed.original_from if mode == "manuel" else parsed.from_address
        subject = (parsed.original_subject if mode == "manuel" else None) or parsed.subject
        result = classify(sender, subject)
        email.kind, email.merchant = result.kind, result.merchant
        details["subject"] = subject
        details["sender_domain"] = domain_of(sender) if sender else None

    email.status = "non_reconnu" if email.kind == "autre" else "analyse"
    email.forwarding_mode = mode
    email.details = cipher.encrypt_json(details, associated_data=details_aad(email))
    email.raw = cipher.encrypt_bytes(raw, associated_data=raw_aad(email))
    email.raw_purge_at = now + timedelta(days=settings.inbound_raw_retention_days)
    session.add(email)
    await session.flush()
    logger.info("Email entrant accepté (%s, %s) : %s", mode, email.kind, email.id)
    return IngestResult("accepte", email.id)
