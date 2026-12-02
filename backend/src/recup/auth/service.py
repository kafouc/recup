"""Logique de la connexion par code email.

Les routes HTTP (``router.py``) ne font que traduire HTTP <-> appels de ces
fonctions. Toute la logique est ici, testable sans serveur web.

Parcours complet :

    request_login_code(email)        -> envoie "Ton code : 482913"
    verify_login_code(email, code)   -> jeton d'accès + jeton de rafraîchissement
    refresh_tokens(refresh)          -> nouvelle paire (l'ancienne est révoquée)
    logout(refresh)                  -> révoque le jeton de rafraîchissement
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from recup.auth import security
from recup.auth.models import LoginCode, RefreshToken
from recup.config import Settings
from recup.core.errors import AppError, InvalidCode, InvalidToken, TooManyRequests
from recup.db.base import utcnow
from recup.email.sender import EmailSender, OutgoingEmail
from recup.users.models import User

logger = logging.getLogger(__name__)


class EmailDeliveryFailed(AppError):
    status_code = 503
    code = "email_delivery_failed"
    message = "L'email n'a pas pu être envoyé, réessaie dans un instant."


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    refresh_token: str


@dataclass(frozen=True)
class LoginResult:
    user: User
    tokens: IssuedTokens
    is_new_user: bool


# --------------------------------------------------------------------------
# 1. Demander un code
# --------------------------------------------------------------------------


async def request_login_code(
    session: AsyncSession, settings: Settings, sender: EmailSender, email: str
) -> None:
    """Crée un code, l'envoie par email.

    La réponse est **la même que l'adresse ait un compte ou non** : sinon,
    n'importe qui pourrait tester si une personne utilise Récup.
    """
    email = security.normalize_email(email)
    email_hash = security.hash_email(settings, email)
    now = utcnow()

    # Limite de débit : au plus N codes par adresse sur la fenêtre.
    # Sans cela, on pourrait bombarder une boîte mail avec nos emails.
    window_start = now - timedelta(minutes=settings.login_code_window_minutes)
    recent = await session.scalar(
        select(func.count())
        .select_from(LoginCode)
        .where(LoginCode.email_hash == email_hash, LoginCode.created_at >= window_start)
    )
    if (recent or 0) >= settings.login_code_max_per_window:
        raise TooManyRequests(headers={"Retry-After": str(settings.login_code_window_minutes * 60)})

    # Un seul code valide à la fois : les anciens sont marqués comme utilisés.
    await session.execute(
        update(LoginCode)
        .where(LoginCode.email_hash == email_hash, LoginCode.consumed_at.is_(None))
        .values(consumed_at=now)
    )

    code = security.generate_login_code()
    session.add(
        LoginCode(
            email_hash=email_hash,
            code_hash=security.hash_login_code(settings, email_hash, code),
            expires_at=now + timedelta(minutes=settings.login_code_minutes),
            created_at=now,
        )
    )
    # flush : envoie l'INSERT à la base sans valider la transaction. Si
    # l'envoi de l'email échoue juste après, l'erreur provoque un rollback et
    # le code n'existe pas (il ne compte donc pas dans la limite de débit).
    await session.flush()

    try:
        await sender.send(
            OutgoingEmail(
                to=email,
                subject=f"Ton code Récup : {code}",
                text=(
                    f"Bonjour,\n\nTon code de connexion à Récup est : {code}\n\n"
                    f"Il est valable {settings.login_code_minutes} minutes.\n"
                    "Si tu n'as rien demandé, ignore cet email : personne ne peut "
                    "se connecter sans ce code.\n"
                ),
            )
        )
    except Exception as exc:
        logger.exception("Échec d'envoi du code de connexion")
        raise EmailDeliveryFailed() from exc
    logger.info("Code de connexion envoyé")


# --------------------------------------------------------------------------
# 2. Vérifier le code
# --------------------------------------------------------------------------


async def verify_login_code(
    session: AsyncSession, settings: Settings, email: str, code: str, device_label: str | None
) -> LoginResult:
    email = security.normalize_email(email)
    email_hash = security.hash_email(settings, email)
    now = utcnow()

    # FOR UPDATE verrouille la ligne jusqu'à la fin de la transaction : deux
    # essais simultanés ne peuvent pas lire le même compteur d'essais et
    # dépasser la limite ensemble.
    login_code = await session.scalar(
        select(LoginCode)
        .where(
            LoginCode.email_hash == email_hash,
            LoginCode.consumed_at.is_(None),
            LoginCode.expires_at > now,
        )
        .order_by(LoginCode.created_at.desc())
        .limit(1)
        .with_for_update()
    )
    # Même message d'erreur dans tous les cas (pas de code, trop d'essais,
    # mauvais code) : on ne donne aucun indice à quelqu'un qui devine.
    if login_code is None or login_code.attempts >= settings.login_code_max_attempts:
        raise InvalidCode()

    given_hash = security.hash_login_code(settings, email_hash, code)
    if not security.codes_match(login_code.code_hash, given_hash):
        login_code.attempts += 1
        # On doit valider l'incrément MAINTENANT : l'erreur levée juste après
        # annulerait sinon la transaction, et le compteur ne bougerait jamais.
        await session.commit()
        raise InvalidCode()

    login_code.consumed_at = now

    # Crée le compte s'il n'existe pas encore ("upsert"). ON CONFLICT DO
    # NOTHING évite une erreur si deux connexions arrivent en même temps.
    inserted_id = await session.scalar(
        insert(User)
        .values(id=uuid.uuid4(), email=email, created_at=now)
        .on_conflict_do_nothing(index_elements=[User.email])
        .returning(User.id)
    )
    user = (await session.scalars(select(User).where(User.email == email))).one()
    user.last_seen_at = now

    tokens = _issue_tokens(session, settings, user.id, family_id=uuid.uuid4(), device_label=device_label)
    logger.info("Connexion réussie user_id=%s nouveau=%s", user.id, inserted_id is not None)
    return LoginResult(user=user, tokens=tokens, is_new_user=inserted_id is not None)


# --------------------------------------------------------------------------
# 3. Rafraîchir les jetons
# --------------------------------------------------------------------------


async def refresh_tokens(session: AsyncSession, settings: Settings, refresh_token: str) -> IssuedTokens:
    """Échange un jeton de rafraîchissement contre une nouvelle paire.

    "Rotation" : chaque jeton de rafraîchissement ne sert qu'une fois. Si un
    jeton déjà utilisé est présenté de nouveau, deux personnes l'ont en
    main (l'utilisateur et un voleur). On ne sait pas laquelle est la bonne,
    donc on révoque toute la famille : les deux devront se reconnecter.
    """
    now = utcnow()
    stored = await session.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == security.hash_refresh_token(refresh_token))
        .with_for_update()
    )
    if stored is None or stored.expires_at <= now:
        raise InvalidToken()

    if stored.revoked_at is not None:
        await session.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == stored.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        await session.commit()  # même raison que pour le compteur d'essais
        logger.warning("Réutilisation d'un jeton révoqué, famille révoquée user_id=%s", stored.user_id)
        raise InvalidToken()

    stored.revoked_at = now
    return _issue_tokens(
        session, settings, stored.user_id, family_id=stored.family_id, device_label=stored.device_label
    )


# --------------------------------------------------------------------------
# 4. Se déconnecter
# --------------------------------------------------------------------------


async def logout(session: AsyncSession, refresh_token: str) -> None:
    """Révoque toute la famille du jeton (cet appareil). Ne dit jamais si le jeton existait."""
    stored = await session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == security.hash_refresh_token(refresh_token))
    )
    if stored is None:
        return
    await session.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == stored.family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=utcnow())
    )


# --------------------------------------------------------------------------
# Outils internes
# --------------------------------------------------------------------------


def _issue_tokens(
    session: AsyncSession,
    settings: Settings,
    user_id: uuid.UUID,
    *,
    family_id: uuid.UUID,
    device_label: str | None,
) -> IssuedTokens:
    now = utcnow()
    refresh = security.generate_refresh_token()
    session.add(
        RefreshToken(
            user_id=user_id,
            token_hash=security.hash_refresh_token(refresh),
            family_id=family_id,
            device_label=device_label,
            expires_at=now + timedelta(days=settings.refresh_token_days),
            created_at=now,
        )
    )
    return IssuedTokens(
        access_token=security.create_access_token(settings, user_id, now=now), refresh_token=refresh
    )
