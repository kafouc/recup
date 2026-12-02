"""Table ``profiles`` : les réponses aux questions d'inscription.

Toutes les réponses sont dans une seule colonne **chiffrée** (``answers``).
On n'a pas besoin de faire des recherches SQL dessus ("tous les étudiants de
Cergy") : seuls les calculs pour la personne elle-même les utilisent. Les
garder chiffrées ne coûte donc rien et protège beaucoup.

``schema_version`` permettra de faire évoluer les questions : si on en
ajoute une, on saura quels profils ont été remplis avec l'ancienne version.
"""

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, LargeBinary
from sqlalchemy.orm import Mapped, mapped_column

from recup.db.base import Base, CreatedAt, utcnow

PROFILE_SCHEMA_VERSION = 1


class Profile(CreatedAt, Base):
    __tablename__ = "profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    answers: Mapped[bytes] = mapped_column(LargeBinary)
    schema_version: Mapped[int] = mapped_column(default=PROFILE_SCHEMA_VERSION)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow)
