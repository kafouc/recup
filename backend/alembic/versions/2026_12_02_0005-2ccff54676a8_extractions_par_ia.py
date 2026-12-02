"""Extractions par IA : la fiche lue dans chaque email reçu.

Générée avec --autogenerate puis relue. ``extractions.fields`` est chiffré
par l'application. Une seule fiche par email (contrainte unique), supprimée
avec l'email ou avec le compte (cascade).

Revision ID: 2ccff54676a8
Revises: 9d2f61b8c4a7
Create Date: 2026-12-02 22:29:18.426838

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "2ccff54676a8"
down_revision: Union[str, Sequence[str], None] = "9d2f61b8c4a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "extractions",
        sa.Column("inbound_email_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("fields", sa.LargeBinary(), nullable=True),
        sa.Column("extractor", sa.String(length=80), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("dropped_count", sa.Integer(), nullable=False),
        sa.Column("truncated", sa.Boolean(), nullable=False),
        sa.Column("error", sa.String(length=40), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["inbound_email_id"],
            ["inbound_emails.id"],
            name=op.f("fk_extractions_inbound_email_id_inbound_emails"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_extractions_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_extractions")),
        sa.UniqueConstraint("inbound_email_id", name=op.f("uq_extractions_inbound_email_id")),
    )
    op.create_index(op.f("ix_extractions_user_id"), "extractions", ["user_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_extractions_user_id"), table_name="extractions")
    op.drop_table("extractions")
