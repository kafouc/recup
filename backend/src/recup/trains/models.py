"""Table ``trips`` : un trajet en train, et la demande d'indemnisation qui va avec.

D'où vient un trajet :
- d'une **réservation** vérifiée par l'utilisateur (une ligne par train de
  la fiche : ``booking_extraction_id`` + ``segment_index``) ;
- d'un **avis de retard** vérifié (``disruption_extraction_id``), rattaché au
  trajet du même train le même jour s'il existe ;
- d'une **saisie à la main** (aucun des deux).

Seule une fiche **vérifiée par l'utilisateur** crée ou modifie un trajet
(ADR 0009) : jamais la lecture brute de l'IA.

Si l'email d'origine est supprimé, le trajet reste (``ON DELETE SET NULL``) :
il peut porter une demande en cours. L'utilisateur le supprime lui-même.

Ce qui est chiffré (🔒) : le détail du trajet (marque, numéro de train,
gares, heures, référence de dossier). En clair : la date du voyage (pour
trier et calculer le délai de demande), le prix, le retard et l'état de la
demande, qui ne disent pas où la personne est allée.

La demande (``claim_*``) : une seule par trajet. L'app montre 3 étapes :
Demande envoyée (``envoyee``), Réponse reçue (``reponse_recue``), Argent
versé (``argent_verse``) ; ou refusée (``refusee``). C'est l'utilisateur qui
dépose la demande chez le transporteur et qui nous dit où elle en est.
"""

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, LargeBinary, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from recup.db.base import Base, CreatedAt, UUIDPrimaryKey, utcnow


class Trip(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "trips"

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    booking_extraction_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("extractions.id", ondelete="SET NULL")
    )
    segment_index: Mapped[int | None] = mapped_column(Integer)
    disruption_extraction_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("extractions.id", ondelete="SET NULL"), index=True
    )
    details: Mapped[bytes] = mapped_column(LargeBinary)  # 🔒 JSON, voir service.TripDetails
    travel_date: Mapped[date | None] = mapped_column(Date)
    price_cents: Mapped[int | None] = mapped_column(Integer)
    # reservation (lu sur la fiche) ou utilisateur (saisi ou corrigé)
    price_source: Mapped[str | None] = mapped_column(String(20))
    delay_minutes: Mapped[int | None] = mapped_column(Integer)
    # avis_transporteur (email de retard) ou declaration_utilisateur
    delay_source: Mapped[str | None] = mapped_column(String(30))
    cancelled: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    claim_status: Mapped[str | None] = mapped_column(String(20))
    claim_rules_version: Mapped[str | None] = mapped_column(String(20))
    claim_expected_cents: Mapped[int | None] = mapped_column(Integer)  # montant calculé à l'envoi
    claim_received_cents: Mapped[int | None] = mapped_column(Integer)
    claim_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    claim_answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    claim_paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint(
            "booking_extraction_id", "segment_index", name="uq_trips_booking_extraction_id_segment_index"
        ),
    )


def details_aad(trip: Trip) -> str:
    return f"trip:details:{trip.user_id}:{trip.id}"
