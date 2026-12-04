"""Table ``extractions`` : la fiche lue dans un email (une par email).

- ``status`` : extrait (fiche utile), vide (rien de vérifiable), suspect
  (l'email donne des ordres à l'IA : pas lu, voir suspicion.py), echec
  (lecteur arrêté, réponse illisible : on réessaie plus tard, 3 fois max).
- ``fields`` 🔒 : la fiche, chiffrée comme le reste du contenu des emails.
- ``extractor`` et ``schema_version`` : qui a lu, avec quelle fiche. Si on
  change de modèle, on sait quelles extractions refaire ou comparer.
- ``dropped_count`` : combien de valeurs ont été retirées (absentes de
  l'email, ou mal formées). Utile pour mesurer la qualité du modèle sans lire les emails.
"""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from recup.db.base import Base, CreatedAt, UUIDPrimaryKey, utcnow


class Extraction(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "extractions"

    inbound_email_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("inbound_emails.id", ondelete="CASCADE"), unique=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(20))
    kind: Mapped[str] = mapped_column(String(40))
    fields: Mapped[bytes | None] = mapped_column(LargeBinary)  # 🔒 JSON de la fiche
    extractor: Mapped[str] = mapped_column(String(80))
    schema_version: Mapped[int] = mapped_column(Integer)
    dropped_count: Mapped[int] = mapped_column(Integer, default=0)
    truncated: Mapped[bool] = mapped_column(Boolean, default=False)
    error: Mapped[str | None] = mapped_column(String(40))
    attempts: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


def fields_aad(extraction: Extraction) -> str:
    """Données associées du chiffrement : la fiche reste liée à son email."""
    return f"extraction:fields:{extraction.user_id}:{extraction.inbound_email_id}"
