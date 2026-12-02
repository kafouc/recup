"""File de tâches : schéma de procrastinate 3.12.0.

Revision ID: 5b1d0c7e2f41
Revises: a69f31930847
Create Date: 2026-12-02

Pourquoi passer par Alembic ? Pour qu'une seule commande
(``alembic upgrade head``) prépare toute la base, en local comme en
production.

Le SQL est **copié** dans ``alembic/sql/`` au lieu d'être lu depuis la
bibliothèque installée : une migration ne doit jamais changer après coup. Le
jour où l'on met à jour procrastinate, on ajoute une nouvelle migration qui
exécute ses fichiers de migration officiels (voir docs/adr/0003).
"""

from collections.abc import Sequence
from pathlib import Path

from alembic import op

revision: str = "5b1d0c7e2f41"
down_revision: str | Sequence[str] | None = "a69f31930847"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SQL = Path(__file__).parent.parent / "sql" / "procrastinate_3.12.0.sql"


def upgrade() -> None:
    op.execute(_SQL.read_text())


def downgrade() -> None:
    # Retirer procrastinate n'a pas d'intérêt en pratique ; on refuse
    # explicitement plutôt que de laisser une base à moitié nettoyée.
    raise NotImplementedError("Le schéma procrastinate ne se désinstalle pas par migration.")
