"""Tests des fonctions cryptographiques (sans base de données)."""

import uuid
from datetime import timedelta

import jwt
import pytest

from recup.auth import security
from recup.config import Settings
from recup.db.base import utcnow


def test_login_code_has_six_digits() -> None:
    for _ in range(200):
        code = security.generate_login_code()
        assert len(code) == 6 and code.isdigit()


def test_email_hash_ignores_case_and_spaces(settings: Settings) -> None:
    assert security.hash_email(settings, " Jean@Example.COM ") == security.hash_email(
        settings, "jean@example.com"
    )


def test_same_code_gives_different_hash_per_email(settings: Settings) -> None:
    a = security.hash_login_code(settings, security.hash_email(settings, "a@example.com"), "123456")
    b = security.hash_login_code(settings, security.hash_email(settings, "b@example.com"), "123456")
    assert a != b


def test_access_token_round_trip(settings: Settings) -> None:
    user_id = uuid.uuid4()
    token = security.create_access_token(settings, user_id)
    assert security.decode_access_token(settings, token) == user_id


def test_expired_access_token_is_rejected(settings: Settings) -> None:
    token = security.create_access_token(settings, uuid.uuid4(), now=utcnow() - timedelta(hours=1))
    with pytest.raises(jwt.ExpiredSignatureError):
        security.decode_access_token(settings, token)


def test_token_signed_with_another_secret_is_rejected(settings: Settings) -> None:
    other = settings.model_copy(update={"jwt_secret": "autre-secret-" + "z" * 32})
    token = security.create_access_token(other, uuid.uuid4())
    with pytest.raises(jwt.InvalidSignatureError):
        security.decode_access_token(settings, token)


def test_unsigned_token_is_rejected(settings: Settings) -> None:
    """L'attaque classique "alg: none" : un jeton sans signature."""
    now = utcnow()
    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "iss": "recup",
            "typ": "access",
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        key=None,
        algorithm="none",
    )
    with pytest.raises(jwt.InvalidTokenError):
        security.decode_access_token(settings, token)


def test_token_of_another_type_is_rejected(settings: Settings) -> None:
    now = utcnow()
    token = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "iss": "recup",
            "typ": "refresh",
            "iat": now,
            "exp": now + timedelta(minutes=5),
        },
        settings.jwt_secret,
        algorithm="HS256",
    )
    with pytest.raises(jwt.InvalidTokenError):
        security.decode_access_token(settings, token)
