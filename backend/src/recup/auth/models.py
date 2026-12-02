"""Tables de la connexion par code email.

Fonctionnement en bref (détails dans ``service.py``) :
1. l'utilisateur donne son email, on lui envoie un code à 6 chiffres
   (table ``login_codes``) ;
2. il saisit le code, on lui donne deux jetons :
   - un jeton d'accès (JWT, 15 min), envoyé à chaque appel d'API ;
   - un jeton de rafraîchissement (30 jours, table ``refresh_tokens``),
     qui sert uniquement à obtenir un nouveau jeton d'accès.

Règle d'or : **on ne stocke jamais un code ou un jeton en clair**, seulement
son empreinte (hash). Une copie de la base volée ne permet donc pas de se
connecter à la place de quelqu'un.
"""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Index, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from recup.db.base import Base, CreatedAt, UUIDPrimaryKey


class LoginCode(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "login_codes"

    # Empreinte HMAC de l'email, pas l'email lui-même : la personne n'a peut-être
    # pas encore de compte, et on ne garde pas d'adresse sans raison.
    email_hash: Mapped[bytes] = mapped_column(LargeBinary(32))
    code_hash: Mapped[bytes] = mapped_column(LargeBinary(32))
    expires_at: Mapped[datetime]
    attempts: Mapped[int] = mapped_column(default=0)
    consumed_at: Mapped[datetime | None]

    # Les deux requêtes fréquentes : "les codes récents pour cet email".
    __table_args__ = (Index("ix_login_codes_email_hash_created_at", "email_hash", "created_at"),)


class RefreshToken(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "refresh_tokens"

    user_id: Mapped[uuid.UUID] = mapped_column(
        # ON DELETE CASCADE : supprimer un compte supprime aussi ses jetons.
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    token_hash: Mapped[bytes] = mapped_column(LargeBinary(32), unique=True)
    # Tous les jetons issus d'une même connexion partagent une "famille".
    # Si un ancien jeton déjà utilisé réapparaît, c'est qu'il a été volé :
    # on révoque toute la famille (voir service.refresh).
    family_id: Mapped[uuid.UUID] = mapped_column(index=True)
    device_label: Mapped[str | None] = mapped_column(String(100))
    expires_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]
