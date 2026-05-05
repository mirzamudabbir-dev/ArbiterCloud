"""Unit tests for JWT and bcrypt auth functions — no DB required."""
import uuid
from datetime import timedelta

import pytest

from app.config import Settings
from app.core.auth import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.core.enums import UserRole
from app.core.exceptions import AuthenticationError

_settings = Settings(
    jwt_secret_key="test-secret-key",
    jwt_algorithm="HS256",
    access_token_expire_minutes=30,
    refresh_token_expire_days=30,
)


def test_hash_password_produces_bcrypt():
    hashed = hash_password("mypassword")
    assert hashed.startswith("$2b$") or hashed.startswith("$2a$")
    assert hashed != "mypassword"


def test_verify_password_correct():
    hashed = hash_password("correct-horse")
    assert verify_password("correct-horse", hashed) is True


def test_verify_password_wrong():
    hashed = hash_password("correct-horse")
    assert verify_password("wrong-guess", hashed) is False


def test_access_token_round_trip():
    user_id = uuid.uuid4()
    tenant_id = uuid.uuid4()
    token = create_access_token(user_id, tenant_id, UserRole.ADMIN, _settings)
    payload = decode_token(token, _settings)
    assert payload["sub"] == str(user_id)
    assert payload["tenant_id"] == str(tenant_id)
    assert payload["role"] == UserRole.ADMIN
    assert payload["type"] == "access"


def test_access_token_engineer_role():
    user_id = uuid.uuid4()
    tenant_id = uuid.uuid4()
    token = create_access_token(user_id, tenant_id, UserRole.ENGINEER, _settings)
    payload = decode_token(token, _settings)
    assert payload["role"] == UserRole.ENGINEER


def test_expired_access_token_raises_authentication_error():
    user_id = uuid.uuid4()
    tenant_id = uuid.uuid4()
    token = create_access_token(
        user_id,
        tenant_id,
        UserRole.ENGINEER,
        _settings,
        expires_delta=timedelta(seconds=-1),
    )
    with pytest.raises(AuthenticationError, match="expired"):
        decode_token(token, _settings)


def test_decode_invalid_token_raises():
    with pytest.raises(AuthenticationError):
        decode_token("not.a.valid.jwt", _settings)


def test_decode_garbage_raises():
    with pytest.raises(AuthenticationError):
        decode_token("", _settings)


def test_refresh_token_returns_token_and_jti():
    user_id = uuid.uuid4()
    token, jti = create_refresh_token(user_id, _settings)
    assert isinstance(token, str)
    assert len(token) > 0
    assert isinstance(jti, str)
    assert len(jti) > 0


def test_refresh_token_has_correct_type():
    user_id = uuid.uuid4()
    token, _ = create_refresh_token(user_id, _settings)
    payload = decode_token(token, _settings)
    assert payload["type"] == "refresh"
    assert payload["sub"] == str(user_id)


def test_refresh_token_jti_is_unique():
    user_id = uuid.uuid4()
    _, jti1 = create_refresh_token(user_id, _settings)
    _, jti2 = create_refresh_token(user_id, _settings)
    assert jti1 != jti2
