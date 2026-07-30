# ruff: noqa: S105, S106

import uuid
from datetime import UTC, datetime

import jwt
from stockhub.core.config import Settings
from stockhub.core.security import (
    decode_access_token,
    hash_opaque_token,
    hash_password,
    issue_token_pair,
    secure_equal,
    verify_password,
)


def test_password_hash_is_not_plaintext_and_verifies() -> None:
    password = "a-strong-development-password"
    encoded = hash_password(password)
    assert encoded != password
    assert encoded.startswith("$argon2id$")
    assert verify_password(password, encoded)
    assert not verify_password("wrong-password", encoded)


def test_access_token_contains_scoped_identity_and_csrf_hash() -> None:
    settings = Settings(jwt_secret="test-secret-that-is-at-least-thirty-two-bytes")
    user_id, tenant_id, session_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    pair = issue_token_pair(
        settings=settings,
        user_id=user_id,
        tenant_id=tenant_id,
        session_id=session_id,
        token_version=3,
        now=datetime.now(UTC),
    )
    claims = decode_access_token(pair.access_token, settings)
    assert claims["sub"] == str(user_id)
    assert claims["tid"] == str(tenant_id)
    assert claims["sid"] == str(session_id)
    assert claims["ver"] == 3
    assert secure_equal(claims["csrf"], hash_opaque_token(pair.csrf_token))


def test_access_token_rejects_wrong_secret() -> None:
    issuer = Settings(jwt_secret="issuer-secret-that-is-at-least-thirty-two-bytes")
    verifier = Settings(jwt_secret="another-secret-that-is-at-least-thirty-two")
    pair = issue_token_pair(
        settings=issuer,
        user_id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        session_id=uuid.uuid4(),
        token_version=1,
    )
    try:
        decode_access_token(pair.access_token, verifier)
    except jwt.InvalidTokenError:
        return
    raise AssertionError("token signed with another secret was accepted")
