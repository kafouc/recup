"""Lancer une simulation d'aides et relire la dernière."""

import uuid
from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from recup.aids.catalog import RULES_REVIEWED_ON, interpret
from recup.aids.models import AidSimulation
from recup.aids.openfisca import OpenFiscaClient
from recup.aids.schemas import AidOut, SimulationOut
from recup.aids.situation import build_situation
from recup.core.crypto import FieldCipher
from recup.core.errors import AppError
from recup.db.base import utcnow
from recup.profiles.service import get_profile


class ProfileMissing(AppError):
    status_code = 409
    code = "profile_missing"
    message = "Complète d'abord ton profil."


def _aad(user_id: uuid.UUID, name: str) -> str:
    return f"aid_simulation:{name}:{user_id}"


def _to_out(sim: AidSimulation, aids: list[AidOut]) -> SimulationOut:
    computed = [a for a in aids if a.reliability == "calcule"]
    return SimulationOut(
        period=sim.period,
        simulated_at=sim.created_at,
        engine_version=sim.engine_version,
        rules_reviewed_on=RULES_REVIEWED_ON,
        total_monthly_cents=sum(a.monthly_cents or 0 for a in computed),
        total_yearly_cents=sum(a.yearly_cents or 0 for a in computed),
        aids=aids,
    )


async def simulate(
    session: AsyncSession, cipher: FieldCipher, engine: OpenFiscaClient, user_id: uuid.UUID
) -> SimulationOut:
    profile = await get_profile(session, cipher, user_id)
    if profile is None:
        raise ProfileMissing()

    now = utcnow()
    period = f"{now.year}-{now.month:02d}"
    situation = build_situation(profile, period)
    calculation = await engine.calculate(situation)
    aids = [AidOut(**asdict(r)) for r in interpret(profile, calculation.data, period)]

    sim = AidSimulation(
        user_id=user_id,
        period=period,
        engine_version=calculation.engine_version,
        inputs=cipher.encrypt_json(situation, associated_data=_aad(user_id, "inputs")),
        results=cipher.encrypt_json([a.model_dump() for a in aids], associated_data=_aad(user_id, "results")),
        created_at=now,
    )
    session.add(sim)
    await session.flush()
    return _to_out(sim, aids)


async def latest(session: AsyncSession, cipher: FieldCipher, user_id: uuid.UUID) -> SimulationOut | None:
    sim = await session.scalar(
        select(AidSimulation)
        .where(AidSimulation.user_id == user_id)
        .order_by(AidSimulation.created_at.desc())
        .limit(1)
    )
    if sim is None:
        return None
    raw = cipher.decrypt_json(sim.results, associated_data=_aad(user_id, "results"))
    return _to_out(sim, [AidOut(**a) for a in raw])
