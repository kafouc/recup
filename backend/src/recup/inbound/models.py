"""Tables des emails transférés.

- ``inbound_addresses`` : le code d'adresse de chaque utilisateur (un seul actif).
- ``inbound_emails`` : chaque email reçu, avec ce qu'on en a compris.

Ce qui est chiffré (🔒) : l'email brut et les détails lisibles (sujet,
code de confirmation...). Ce qui est en clair : le type (« train »), le
nom du marchand (« SNCF Connect »), le statut. Ce sont des valeurs de nos
propres listes, utiles pour les statistiques et qui ne révèlent rien de
plus que « cette personne a pris le train ».

L'email brut est effacé au plus tard au bout de 7 jours (``raw_purge_at``).
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, LargeBinary, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from recup.db.base import Base, CreatedAt, UUIDPrimaryKey


class InboundAddress(CreatedAt, Base):
    __tablename__ = "inbound_addresses"

    # Une seule adresse par utilisateur : régénérer remplace le code.
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    token: Mapped[str] = mapped_column(String(16), unique=True)


class InboundEmail(UUIDPrimaryKey, Base):
    __tablename__ = "inbound_emails"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    # Empreinte du Message-ID : évite de traiter deux fois le même email.
    message_id_hash: Mapped[bytes] = mapped_column(LargeBinary(32))
    # recu, analyse, non_reconnu, refuse
    status: Mapped[str] = mapped_column(String(20))
    # Pour un refus : expediteur_non_autorise, trop_volumineux...
    rejection_reason: Mapped[str | None] = mapped_column(String(40))
    forwarding_mode: Mapped[str | None] = mapped_column(String(20))  # manuel, automatique, confirmation
    kind: Mapped[str | None] = mapped_column(String(40))
    merchant: Mapped[str | None] = mapped_column(String(80))
    details: Mapped[bytes | None] = mapped_column(LargeBinary)  # 🔒 JSON : sujet, domaine, code...
    raw: Mapped[bytes | None] = mapped_column(LargeBinary)  # 🔒 email complet, effacé à raw_purge_at
    raw_purge_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint("user_id", "message_id_hash", name="uq_inbound_emails_user_id_message_id_hash"),
        Index("ix_inbound_emails_user_id_received_at", "user_id", "received_at"),
        Index("ix_inbound_emails_raw_purge_at", "raw_purge_at"),
    )
