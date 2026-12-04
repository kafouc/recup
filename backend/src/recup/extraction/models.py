"""Table ``extractions`` : la fiche lue dans un email (une par email).

- ``status`` : extrait (fiche utile), vide (rien de vérifiable), suspect
  (l'email donne des ordres à l'IA : pas lu, voir suspicion.py), echec
  (lecteur arrêté, réponse illisible : on réessaie plus tard, 3 fois max).
- ``fields`` 🔒 : la fiche, chiffrée comme le reste du contenu des emails.
- ``extractor`` et ``schema_version`` : qui a lu, avec quelle fiche. Si on
  change de modèle, on sait quelles extractions refaire ou comparer.
- ``dropped_count`` : combien de valeurs ont été retirées (absentes de
  l'email, ou mal formées). Utile pour mesurer la qualité du modèle sans
  lire les emails.
- ``confirmed_fields`` 🔒, ``confirmed_at`` : la fiche **vérifiée par
  l'utilisateur** (écran de confirmation). C'est elle, et elle seule, qui
  servira aux démarches. La fiche de l'IA (``fields``) est gardée à côté :
  ``corrected_count`` (nombre de valeurs changées par l'utilisateur) mesure
  la qualité du modèle sur de vrais emails, sans lire leur contenu.
- Statut ``non_lu`` : l'IA n'a pas lu cet email (lecture désactivée, ou
  pas encore passée) et l'utilisateur a rempli la fiche lui-même.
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
    confirmed_fields: Mapped[bytes | None] = mapped_column(LargeBinary)  # 🔒 fiche vérifiée
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    corrected_count: Mapped[int | None] = mapped_column(Integer)


def fields_aad(extraction: Extraction) -> str:
    """Données associées du chiffrement : la fiche reste liée à son email."""
    return f"extraction:fields:{extraction.user_id}:{extraction.inbound_email_id}"


def confirmed_aad(extraction: Extraction) -> str:
    return f"extraction:confirmed:{extraction.user_id}:{extraction.inbound_email_id}"
