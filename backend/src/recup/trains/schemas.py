import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ClaimStatus = Literal["envoyee", "reponse_recue", "argent_verse", "refusee"]


def _local(value: datetime | None) -> datetime | None:
    """Heure écrite sur le billet (heure locale) : on ignore un éventuel fuseau."""
    return value.replace(tzinfo=None) if value is not None else None


class TripFields(BaseModel):
    """Ce que l'utilisateur peut saisir ou corriger sur un trajet."""

    model_config = ConfigDict(extra="forbid")

    carrier: str | None = Field(None, max_length=60)
    train_number: str | None = Field(None, max_length=12)
    origin: str | None = Field(None, max_length=80)
    destination: str | None = Field(None, max_length=80)
    departure: datetime | None = None
    arrival: datetime | None = None
    booking_reference: str | None = Field(None, max_length=20)
    price_cents: int | None = Field(None, ge=0, le=1_000_000)
    # Retard à l'arrivée à la destination finale, en minutes.
    delay_minutes: int | None = Field(None, ge=0, le=7 * 24 * 60)
    cancelled: bool | None = None

    @field_validator("departure", "arrival")
    @classmethod
    def _strip_tz(cls, value: datetime | None) -> datetime | None:
        return _local(value)


class TripIn(TripFields):
    """Trajet saisi à la main (sans email) : la date de départ est obligatoire."""

    departure: datetime


class ClaimIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ClaimStatus
    # Montant reçu, obligatoire pour « argent_verse ».
    received_cents: int | None = Field(None, gt=0, le=1_000_000)


class CompensationOut(BaseModel):
    """Ce que dit la règle (recup/trains/rules.py). ``amount_cents`` n'est
    rempli que si tout est connu (ADR 0007)."""

    scheme: str  # g30, ouigo, europe, ter, inconnu
    status: str  # a_reclamer, automatique, pas_de_droit, a_completer, a_verifier, delai_depasse
    reliability: str  # calcule, probable, a_saisir
    percent: int | None
    amount_cents: int | None
    payment: str | None  # bon, au_choix, inconnu
    missing: list[str]  # carrier, delay, price
    deadline: date | None
    below_minimum: bool
    next_band_minutes: int | None
    info_url: str | None
    rules_version: str


class ClaimOut(BaseModel):
    status: ClaimStatus
    expected_cents: int | None
    received_cents: int | None
    sent_at: datetime | None
    answered_at: datetime | None
    paid_at: datetime | None


class TripOut(BaseModel):
    id: uuid.UUID
    source: Literal["reservation", "avis_retard", "saisie"]
    carrier: str | None
    train_number: str | None
    origin: str | None
    destination: str | None
    departure: datetime | None
    arrival: datetime | None
    booking_reference: str | None
    travel_date: date | None
    price_cents: int | None
    price_source: str | None
    delay_minutes: int | None
    delay_source: str | None
    cancelled: bool
    compensation: CompensationOut
    claim: ClaimOut | None


class TrainsOut(BaseModel):
    trips: list[TripOut]
    # Montants calculés encore à recevoir (demande à faire ou en cours).
    pending_cents: int
    # Argent versé, déclaré par l'utilisateur.
    recovered_cents: int
    rules_reviewed_on: date
