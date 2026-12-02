from datetime import date, datetime

from pydantic import BaseModel

from recup.aids.catalog import Reliability


class AidOut(BaseModel):
    id: str
    name: str
    description: str
    reliability: Reliability
    monthly_cents: int | None
    yearly_cents: int | None
    explanation: str
    info_url: str
    apply_url: str


class SimulationOut(BaseModel):
    period: str
    simulated_at: datetime
    engine_version: str
    rules_reviewed_on: date
    # Somme des seules aides au montant calculé (les "probables" n'ont pas de montant).
    total_monthly_cents: int
    total_yearly_cents: int
    aids: list[AidOut]
