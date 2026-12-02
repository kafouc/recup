"""Fonctions cryptographiques de la connexion.

Rien ici ne touche la base de données : ce sont des fonctions pures, faciles
à tester une par une.

Vocabulaire :
- **HMAC** : une empreinte calculée avec une clé secrète. Même avec la base
  de données, sans la clé on ne peut ni retrouver l'email, ni tester des
  codes au hasard hors ligne.
- **JWT** : un petit texte signé qui dit "cet utilisateur, jusqu'à telle
  heure". L'API vérifie la signature sans interroger la base.
"""

import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta

import jwt

from recup.config import Settings
from recup.db.base import utcnow

_JWT_ALGORITHM = "HS256"
_JWT_ISSUER = "recup"


def normalize_email(email: str) -> str:
    """Une même adresse doit toujours donner la même empreinte."""
    return email.strip().lower()


def hash_email(settings: Settings, email: str) -> bytes:
    return hmac.new(settings.hash_key.encode(), normalize_email(email).encode(), hashlib.sha256).digest()


def generate_login_code() -> str:
    """Code à 6 chiffres, tiré avec un générateur cryptographique.

    ``random.randint`` serait prévisible : on utilise toujours ``secrets``
    pour tout ce qui protège un accès.
    """
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_login_code(settings: Settings, email_hash: bytes, code: str) -> bytes:
    # On mélange l'email au code : le même code "123456" donne une empreinte
    # différente pour chaque adresse.
    return hmac.new(settings.hash_key.encode(), email_hash + b":" + code.encode(), hashlib.sha256).digest()


def codes_match(expected_hash: bytes, given_hash: bytes) -> bool:
    # compare_digest met le même temps que les valeurs soient proches ou non :
    # on ne peut pas deviner le code en mesurant le temps de réponse.
    return hmac.compare_digest(expected_hash, given_hash)


def generate_refresh_token() -> str:
    """Jeton opaque de 256 bits, encodé pour pouvoir circuler en JSON."""
    return secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> bytes:
    # Le jeton est déjà totalement aléatoire et long : un simple SHA-256 suffit
    # (personne ne peut tester toutes les possibilités).
    return hashlib.sha256(token.encode()).digest()


def create_access_token(settings: Settings, user_id: uuid.UUID, *, now: datetime | None = None) -> str:
    now = now or utcnow()
    payload = {
        "sub": str(user_id),
        "iss": _JWT_ISSUER,
        "typ": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=_JWT_ALGORITHM)


def decode_access_token(settings: Settings, token: str) -> uuid.UUID:
    """Renvoie l'identifiant de l'utilisateur, ou lève ``jwt.InvalidTokenError``.

    On impose l'algorithme attendu : sans cela, un attaquant pourrait
    fabriquer un jeton signé avec "none" (aucune signature).
    """
    payload = jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[_JWT_ALGORITHM],
        issuer=_JWT_ISSUER,
        options={"require": ["exp", "iat", "sub", "iss"]},
    )
    if payload.get("typ") != "access":
        raise jwt.InvalidTokenError("type de jeton inattendu")
    try:
        return uuid.UUID(payload["sub"])
    except ValueError as exc:
        raise jwt.InvalidTokenError("sujet invalide") from exc
