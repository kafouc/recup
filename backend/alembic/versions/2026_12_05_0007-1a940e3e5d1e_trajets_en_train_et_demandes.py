"""Trajets en train et suivi des demandes d'indemnisation (étape 5).

Générée avec --autogenerate puis relue. ``trips.details`` est chiffré par
l'application (marque, numéro de train, gares, heures, référence de
dossier). Les liens vers les fiches (``extractions``) passent à NULL si
l'email est supprimé : le trajet et sa demande restent, l'utilisateur les
supprime lui-même. Tout part avec le compte (cascade sur ``users``).

Revision ID: 1a940e3e5d1e
Revises: 4e8b1c2d9f30
Create Date: 2026-12-05 20:28:52.879269

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "1a940e3e5d1e"
down_revision: Union[str, Sequence[str], None] = "4e8b1c2d9f30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "trips",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("booking_extraction_id", sa.Uuid(), nullable=True),
        sa.Column("segment_index", sa.Integer(), nullable=True),
        sa.Column("disruption_extraction_id", sa.Uuid(), nullable=True),
        sa.Column("details", sa.LargeBinary(), nullable=False),
        sa.Column("travel_date", sa.Date(), nullable=True),
        sa.Column("price_cents", sa.Integer(), nullable=True),
        sa.Column("price_source", sa.String(length=20), nullable=True),
        sa.Column("delay_minutes", sa.Integer(), nullable=True),
        sa.Column("delay_source", sa.String(length=30), nullable=True),
        sa.Column("cancelled", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("claim_status", sa.String(length=20), nullable=True),
        sa.Column("claim_rules_version", sa.String(length=20), nullable=True),
        sa.Column("claim_expected_cents", sa.Integer(), nullable=True),
        sa.Column("claim_received_cents", sa.Integer(), nullable=True),
        sa.Column("claim_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("claim_answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("claim_paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["booking_extraction_id"],
            ["extractions.id"],
            name=op.f("fk_trips_booking_extraction_id_extractions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["disruption_extraction_id"],
            ["extractions.id"],
            name=op.f("fk_trips_disruption_extraction_id_extractions"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_trips_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_trips")),
        sa.UniqueConstraint(
            "booking_extraction_id", "segment_index", name="uq_trips_booking_extraction_id_segment_index"
        ),
    )
    op.create_index(
        op.f("ix_trips_disruption_extraction_id"), "trips", ["disruption_extraction_id"], unique=False
    )
    op.create_index(op.f("ix_trips_user_id"), "trips", ["user_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_trips_user_id"), table_name="trips")
    op.drop_index(op.f("ix_trips_disruption_extraction_id"), table_name="trips")
    op.drop_table("trips")
