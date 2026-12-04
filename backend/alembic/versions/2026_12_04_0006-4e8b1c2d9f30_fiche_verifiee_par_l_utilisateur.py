"""Fiche vérifiée par l'utilisateur (écran de confirmation).

Trois colonnes dans ``extractions`` : la fiche vérifiée (chiffrée), la date
de vérification et le nombre de valeurs corrigées. La fiche lue par l'IA
reste dans ``fields`` : on peut ainsi mesurer la qualité du modèle sur de
vrais emails sans lire leur contenu.

Revision ID: 4e8b1c2d9f30
Revises: 2ccff54676a8
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "4e8b1c2d9f30"
down_revision: str | None = "2ccff54676a8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("extractions", sa.Column("confirmed_fields", sa.LargeBinary(), nullable=True))
    op.add_column("extractions", sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("extractions", sa.Column("corrected_count", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("extractions", "corrected_count")
    op.drop_column("extractions", "confirmed_at")
    op.drop_column("extractions", "confirmed_fields")
