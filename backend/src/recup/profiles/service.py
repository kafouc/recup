"""Lire et enregistrer le profil, avec chiffrement transparent."""

import uuid

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from recup.core.crypto import FieldCipher
from recup.db.base import utcnow
from recup.profiles.models import PROFILE_SCHEMA_VERSION, Profile
from recup.profiles.schemas import ProfileIn, ProfileOut


def _aad(user_id: uuid.UUID) -> str:
    return f"profile:{user_id}"


async def get_profile(session: AsyncSession, cipher: FieldCipher, user_id: uuid.UUID) -> ProfileOut | None:
    profile = await session.get(Profile, user_id)
    if profile is None:
        return None
    answers = cipher.decrypt_json(profile.answers, associated_data=_aad(user_id))
    return ProfileOut(**answers, updated_at=profile.updated_at.isoformat())


async def save_profile(
    session: AsyncSession, cipher: FieldCipher, user_id: uuid.UUID, data: ProfileIn
) -> ProfileOut:
    # mode="json" : les dates deviennent du texte ("2003-05-01"), sérialisable.
    blob = cipher.encrypt_json(data.model_dump(mode="json"), associated_data=_aad(user_id))
    now = utcnow()
    profile = await session.get(Profile, user_id)
    if profile is None:
        profile = Profile(user_id=user_id, answers=blob, created_at=now, updated_at=now)
        session.add(profile)
    else:
        profile.answers = blob
        profile.schema_version = PROFILE_SCHEMA_VERSION
        profile.updated_at = now
    await session.flush()
    return ProfileOut(**data.model_dump(), updated_at=now.isoformat())


async def has_profile(session: AsyncSession, user_id: uuid.UUID) -> bool:
    return bool(await session.scalar(select(exists().where(Profile.user_id == user_id))))
