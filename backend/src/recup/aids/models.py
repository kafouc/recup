"""Table ``aid_simulations`` : chaque calcul d'aides, gardé tel quel.

Pourquoi garder chaque simulation ? Pour pouvoir expliquer plus tard un
montant affiché ("pourquoi l'app m'a dit 230 € en décembre ?") : on garde
les données envoyées, la réponse et la version exacte d'OpenFisca.
Entrées et résultats sont chiffrés (ils révèlent revenus et situation).
"""

import uuid

from sqlalchemy import ForeignKey, Index, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from recup.db.base import Base, CreatedAt, UUIDPrimaryKey


class AidSimulation(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "aid_simulations"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    period: Mapped[str] = mapped_column(String(7))  # "AAAA-MM"
    engine_version: Mapped[str] = mapped_column(String(80))
    inputs: Mapped[bytes] = mapped_column(LargeBinary)  # situation envoyée à OpenFisca
    results: Mapped[bytes] = mapped_column(LargeBinary)  # aides interprétées (catalog.py)

    __table_args__ = (Index("ix_aid_simulations_user_id_created_at", "user_id", "created_at"),)
