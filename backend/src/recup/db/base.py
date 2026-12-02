"""Base commune à tous les modèles SQLAlchemy.

Conventions appliquées partout (voir docs/plan-v1.md, section 2) :
- clé primaire ``id`` de type UUID, générée par l'application (pas de
  compteur 1, 2, 3... qui permettrait de deviner les identifiants des autres) ;
- dates ``timestamptz`` toujours en UTC ;
- noms de contraintes prévisibles, pour que les migrations Alembic restent
  lisibles et reproductibles.
"""

import uuid
from datetime import UTC, datetime
from typing import Any, ClassVar

from sqlalchemy import DateTime, MetaData
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Sans convention de nommage, PostgreSQL invente des noms de contraintes
# différents selon les machines, ce qui casse les migrations futures.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def utcnow() -> datetime:
    """Heure actuelle en UTC, avec fuseau (jamais de date "naïve")."""
    return datetime.now(UTC)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    # Toutes les colonnes datetime sont "avec fuseau" (timestamptz).
    type_annotation_map: ClassVar[dict[Any, Any]] = {datetime: DateTime(timezone=True)}


class UUIDPrimaryKey:
    """À hériter pour obtenir une colonne ``id`` UUID."""

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)


class CreatedAt:
    """À hériter pour obtenir une colonne ``created_at`` remplie automatiquement."""

    created_at: Mapped[datetime] = mapped_column(default=utcnow)
