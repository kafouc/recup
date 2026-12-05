"""Trajets en train : les créer à partir des fiches vérifiées, calculer ce
qui est dû, suivre la demande.

Le détail d'un trajet (``TripDetails``) est chiffré. Pour retrouver « le même
train le même jour » (un avis de retard qui arrive après la réservation),
on déchiffre les trajets de l'utilisateur : il en a peu, et la base ne voit
jamais les numéros de train en clair.
"""

import re
import uuid
from dataclasses import asdict
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from recup.core.crypto import FieldCipher
from recup.core.errors import AppError
from recup.db.base import utcnow
from recup.extraction.schemas import Disruption, TrainBooking
from recup.inbound.classify import merchant_category
from recup.trains import rules
from recup.trains.models import Trip, details_aad
from recup.trains.schemas import (
    ClaimIn,
    ClaimOut,
    CompensationOut,
    TrainsOut,
    TripFields,
    TripIn,
    TripOut,
)

LIST_LIMIT = 200

# Marchands qui ne vendent qu'une seule marque de train : si la fiche ne dit
# pas la marque, l'expéditeur de l'email la donne (c'est un fait, pas une
# supposition).
_SINGLE_BRAND = {"Ouigo": "OUIGO", "Eurostar": "Eurostar", "TGV Lyria": "TGV Lyria"}


class TripNotFound(AppError):
    status_code = 404
    code = "trip_not_found"
    message = "Trajet introuvable."


class ClaimNotAllowed(AppError):
    status_code = 409
    code = "claim_not_allowed"
    message = "Cette étape n'est pas possible pour ce trajet."


class TripDetails(BaseModel):
    """Le contenu chiffré d'un trajet."""

    carrier: str | None = None
    train_number: str | None = None
    origin: str | None = None
    destination: str | None = None
    departure: datetime | None = None
    arrival: datetime | None = None
    booking_reference: str | None = None


def _today() -> date:
    return utcnow().date()


def _number(value: str | None) -> str | None:
    """ "TGV 6611" -> "6611" : on compare les numéros sans la marque ni les espaces."""
    if not value:
        return None
    digits = re.sub(r"\D", "", value)
    return digits or value.strip().upper()


def _read(cipher: FieldCipher, trip: Trip) -> TripDetails:
    return TripDetails.model_validate(cipher.decrypt_json(trip.details, associated_data=details_aad(trip)))


def _write(cipher: FieldCipher, trip: Trip, details: TripDetails) -> None:
    trip.details = cipher.encrypt_json(details.model_dump(mode="json"), associated_data=details_aad(trip))
    trip.travel_date = details.departure.date() if details.departure else None
    trip.updated_at = utcnow()


def _new_trip(user_id: uuid.UUID) -> Trip:
    return Trip(id=uuid.uuid4(), user_id=user_id, cancelled=False, created_at=utcnow())


def compensation_for(trip: Trip, details: TripDetails, today: date | None = None) -> rules.Compensation:
    return rules.compute(
        carrier=details.carrier,
        delay_minutes=trip.delay_minutes,
        cancelled=trip.cancelled,
        price_cents=trip.price_cents,
        travel_date=trip.travel_date,
        today=today or _today(),
    )


def trip_out(cipher: FieldCipher, trip: Trip, today: date | None = None) -> TripOut:
    details = _read(cipher, trip)
    compensation = compensation_for(trip, details, today)
    scheme = rules.SCHEMES[compensation.scheme]
    values = asdict(compensation)
    values["missing"] = list(compensation.missing)
    return TripOut(
        id=trip.id,
        source=(
            "reservation"
            if trip.booking_extraction_id
            else "avis_retard"
            if trip.disruption_extraction_id
            else "saisie"
        ),
        **details.model_dump(),
        travel_date=trip.travel_date,
        price_cents=trip.price_cents,
        price_source=trip.price_source,
        delay_minutes=trip.delay_minutes,
        delay_source=trip.delay_source,
        cancelled=trip.cancelled,
        compensation=CompensationOut(
            **values, info_url=scheme.info_url or None, rules_version=rules.RULES_VERSION
        ),
        claim=(
            ClaimOut(
                status=trip.claim_status,
                expected_cents=trip.claim_expected_cents,
                received_cents=trip.claim_received_cents,
                sent_at=trip.claim_sent_at,
                answered_at=trip.claim_answered_at,
                paid_at=trip.claim_paid_at,
            )
            if trip.claim_status
            else None
        ),
    )


# --- Lecture ------------------------------------------------------------------------


async def _trips(session: AsyncSession, user_id: uuid.UUID) -> list[Trip]:
    return list(
        await session.scalars(
            select(Trip)
            .where(Trip.user_id == user_id)
            .order_by(Trip.travel_date.desc().nulls_last(), Trip.created_at.desc())
            .limit(LIST_LIMIT)
        )
    )


async def list_trips(session: AsyncSession, cipher: FieldCipher, user_id: uuid.UUID) -> TrainsOut:
    trips = [trip_out(cipher, trip) for trip in await _trips(session, user_id)]
    pending = 0
    recovered = 0
    for trip in trips:
        claim_status = trip.claim.status if trip.claim else None
        if claim_status == "argent_verse":
            recovered += trip.claim.received_cents or 0  # type: ignore[union-attr]
        elif claim_status == "refusee":
            continue
        elif claim_status is not None or trip.compensation.status in ("a_reclamer", "automatique"):
            # Seulement les montants calculés : un montant inconnu ne compte pas.
            pending += trip.compensation.amount_cents or 0
    return TrainsOut(
        trips=trips,
        pending_cents=pending,
        recovered_cents=recovered,
        rules_reviewed_on=rules.RULES_REVIEWED_ON,
    )


async def _get(session: AsyncSession, user_id: uuid.UUID, trip_id: uuid.UUID) -> Trip:
    # Le filtre sur user_id empêche de lire ou modifier le trajet d'un autre.
    trip = await session.scalar(select(Trip).where(Trip.id == trip_id, Trip.user_id == user_id))
    if trip is None:
        raise TripNotFound()
    return trip


# --- Saisie et corrections -------------------------------------------------------------

_DETAIL_FIELDS = set(TripDetails.model_fields)


def _apply(cipher: FieldCipher, trip: Trip, details: TripDetails, body: TripFields) -> None:
    """N'applique que les champs envoyés (un champ absent ne change pas)."""
    sent = body.model_fields_set
    changes = {name: getattr(body, name) for name in sent & _DETAIL_FIELDS}
    _write(cipher, trip, details.model_copy(update=changes))
    if "price_cents" in sent:
        trip.price_cents = body.price_cents
        trip.price_source = "utilisateur" if body.price_cents is not None else None
    if "delay_minutes" in sent:
        trip.delay_minutes = body.delay_minutes
        trip.delay_source = "declaration_utilisateur" if body.delay_minutes is not None else None
    if "cancelled" in sent:
        trip.cancelled = bool(body.cancelled)


async def create_trip(
    session: AsyncSession, cipher: FieldCipher, user_id: uuid.UUID, body: TripIn
) -> TripOut:
    trip = _new_trip(user_id)
    body.model_fields_set.add("departure")  # obligatoire, toujours appliqué
    _apply(cipher, trip, TripDetails(), body)
    session.add(trip)
    await session.flush()
    return trip_out(cipher, trip)


async def update_trip(
    session: AsyncSession, cipher: FieldCipher, user_id: uuid.UUID, trip_id: uuid.UUID, body: TripFields
) -> TripOut:
    trip = await _get(session, user_id, trip_id)
    _apply(cipher, trip, _read(cipher, trip), body)
    return trip_out(cipher, trip)


async def delete_trip(session: AsyncSession, user_id: uuid.UUID, trip_id: uuid.UUID) -> None:
    await session.delete(await _get(session, user_id, trip_id))


# --- La demande ------------------------------------------------------------------------


async def set_claim(
    session: AsyncSession, cipher: FieldCipher, user_id: uuid.UUID, trip_id: uuid.UUID, body: ClaimIn
) -> TripOut:
    """L'utilisateur nous dit où en est sa demande. C'est lui qui la dépose
    chez le transporteur : on ne fait que suivre."""
    trip = await _get(session, user_id, trip_id)
    compensation = compensation_for(trip, _read(cipher, trip))
    now = utcnow()
    if body.status == "envoyee":
        if trip.claim_status is None and compensation.status != "a_reclamer":
            raise ClaimNotAllowed("Rien à réclamer pour ce trajet (ou il manque une information).")
    elif body.status == "argent_verse":
        if body.received_cents is None:
            raise ClaimNotAllowed("Indique le montant reçu.")
        # OUIGO paie sans demande : on peut noter directement l'argent reçu.
        if trip.claim_status is None and compensation.status != "automatique":
            raise ClaimNotAllowed("Indique d'abord que tu as envoyé ta demande.")
    elif trip.claim_status is None:
        raise ClaimNotAllowed("Indique d'abord que tu as envoyé ta demande.")

    if trip.claim_status is None:
        # OUIGO (automatique) : l'argent arrive sans demande, rien n'a été envoyé.
        trip.claim_sent_at = None if body.status == "argent_verse" else now
        trip.claim_expected_cents = compensation.amount_cents
        trip.claim_rules_version = rules.RULES_VERSION
    if body.status == "envoyee":
        # Retour en arrière (erreur de saisie) : on efface les étapes suivantes.
        trip.claim_answered_at = trip.claim_paid_at = None
        trip.claim_received_cents = None
    elif body.status in ("reponse_recue", "refusee"):
        trip.claim_answered_at = trip.claim_answered_at or now
        trip.claim_paid_at = None
        trip.claim_received_cents = None
    else:  # argent_verse
        trip.claim_answered_at = trip.claim_answered_at or now
        trip.claim_paid_at = now
        trip.claim_received_cents = body.received_cents
    trip.claim_status = body.status
    trip.updated_at = now
    return trip_out(cipher, trip)


async def clear_claim(
    session: AsyncSession, cipher: FieldCipher, user_id: uuid.UUID, trip_id: uuid.UUID
) -> TripOut:
    """Annule le suivi (demande notée par erreur)."""
    trip = await _get(session, user_id, trip_id)
    trip.claim_status = trip.claim_rules_version = None
    trip.claim_expected_cents = trip.claim_received_cents = None
    trip.claim_sent_at = trip.claim_answered_at = trip.claim_paid_at = None
    trip.updated_at = utcnow()
    return trip_out(cipher, trip)


# --- Depuis les fiches vérifiées (écran de confirmation) ---------------------------


async def _same_train(
    session: AsyncSession,
    cipher: FieldCipher,
    user_id: uuid.UUID,
    number: str | None,
    day: date | None,
    *,
    exclude: set[uuid.UUID],
) -> Trip | None:
    """Le trajet du même train le même jour, s'il existe déjà."""
    if number is None or day is None:
        return None
    candidates = await session.scalars(select(Trip).where(Trip.user_id == user_id, Trip.travel_date == day))
    for trip in candidates:
        if trip.id not in exclude and _number(_read(cipher, trip).train_number) == number:
            return trip
    return None


async def _from_booking(
    session: AsyncSession,
    cipher: FieldCipher,
    user_id: uuid.UUID,
    extraction_id: uuid.UUID,
    merchant: str | None,
    booking: TrainBooking,
) -> None:
    existing = {
        trip.segment_index: trip
        for trip in await session.scalars(select(Trip).where(Trip.booking_extraction_id == extraction_id))
    }
    kept: set[uuid.UUID] = set()
    for index, segment in enumerate(booking.segments):
        departure = segment.departure
        trip = existing.get(index) or await _same_train(
            session,
            cipher,
            user_id,
            _number(segment.train_number),
            departure.date() if departure else None,
            exclude=kept | {t.id for t in existing.values()},
        )
        if trip is None:
            trip = _new_trip(user_id)
            session.add(trip)
        trip.booking_extraction_id, trip.segment_index = extraction_id, index
        kept.add(trip.id)
        details = TripDetails(
            carrier=segment.carrier or _SINGLE_BRAND.get(merchant or ""),
            train_number=segment.train_number,
            origin=segment.origin,
            destination=segment.destination,
            departure=segment.departure,
            arrival=segment.arrival,
            booking_reference=booking.booking_reference,
        )
        _write(cipher, trip, details)
        # Le prix total n'est le prix du trajet que s'il n'y a qu'un train
        # (pour un aller-retour, on ne sait pas comment il se partage).
        if trip.price_source != "utilisateur":
            single = len(booking.segments) == 1 and booking.total_price is not None
            trip.price_cents = round(booking.total_price * 100) if single else None  # type: ignore[operator]
            trip.price_source = "reservation" if single else None

    # Lignes retirées de la fiche : on supprime leur trajet, sauf s'il porte
    # une demande ou un retard (on le garde, détaché de la fiche).
    for trip in existing.values():
        if trip.id in kept:
            continue
        if trip.claim_status is None and trip.disruption_extraction_id is None:
            await session.delete(trip)
        else:
            trip.booking_extraction_id = trip.segment_index = None


async def _from_disruption(
    session: AsyncSession,
    cipher: FieldCipher,
    user_id: uuid.UUID,
    extraction_id: uuid.UUID,
    merchant: str | None,
    disruption: Disruption,
) -> None:
    departure = disruption.scheduled_departure
    trip = await session.scalar(
        select(Trip).where(Trip.disruption_extraction_id == extraction_id, Trip.user_id == user_id)
    ) or await _same_train(
        session,
        cipher,
        user_id,
        _number(disruption.service_number),
        departure.date() if departure else None,
        exclude=set(),
    )
    if trip is None:
        trip = _new_trip(user_id)
        session.add(trip)
        details = TripDetails()
    else:
        details = _read(cipher, trip)
    trip.disruption_extraction_id = extraction_id
    # L'avis de retard complète le trajet sans effacer ce qu'on sait déjà.
    _write(
        cipher,
        trip,
        details.model_copy(
            update={
                "carrier": details.carrier or disruption.carrier or _SINGLE_BRAND.get(merchant or ""),
                "train_number": details.train_number or disruption.service_number,
                "origin": details.origin or disruption.origin,
                "destination": details.destination or disruption.destination,
                "departure": details.departure or departure,
            }
        ),
    )
    if disruption.delay_minutes is not None:
        trip.delay_minutes, trip.delay_source = disruption.delay_minutes, "avis_transporteur"
    if disruption.cancelled is not None:
        trip.cancelled = disruption.cancelled


async def sync_from_fiche(
    session: AsyncSession,
    cipher: FieldCipher,
    *,
    user_id: uuid.UUID,
    extraction_id: uuid.UUID,
    kind: str,
    merchant: str | None,
    fields: dict[str, Any],
) -> None:
    """Appelé quand l'utilisateur confirme une fiche : réservation de train
    ou avis de retard d'un train. Les autres fiches ne touchent pas aux trajets."""
    try:
        if kind == "train":
            await _from_booking(
                session, cipher, user_id, extraction_id, merchant, TrainBooking.model_validate(fields)
            )
        elif kind == "perturbation":
            disruption = Disruption.model_validate(fields)
            is_train = disruption.mode == "train" or (
                disruption.mode is None and merchant_category(merchant) == "train"
            )
            if is_train:
                await _from_disruption(session, cipher, user_id, extraction_id, merchant, disruption)
    except ValidationError:  # déjà validée par l'écran de confirmation ; par prudence
        return
    await session.flush()
