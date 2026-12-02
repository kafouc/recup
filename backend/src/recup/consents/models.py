"""Table ``consents`` : l'historique des accords donnés par l'utilisateur.

RGPD : pour certains traitements (lire les emails transférés), on demande
un accord explicite, et il faut pouvoir **prouver** ce qui a été accepté,
quand, et avec quel texte. D'où ``text_version`` : si le texte change, on
redemande l'accord.

On ne modifie jamais une ligne pour dire "accordé" : on en ajoute une.
Un retrait remplit ``revoked_at``. L'historique complet reste lisible.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from recup.db.base import Base, UUIDPrimaryKey


class Consent(UUIDPrimaryKey, Base):
    __tablename__ = "consents"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    purpose: Mapped[str] = mapped_column(String(40))  # ex. "traitement_emails"
    text_version: Mapped[str] = mapped_column(String(20))  # version du texte affiché
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (Index("ix_consents_user_id_purpose", "user_id", "purpose"),)
