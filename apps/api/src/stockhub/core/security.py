import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from stockhub.core.config import Settings

password_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4)


@dataclass(frozen=True, slots=True)
class TokenPair:
    access_token: str
    refresh_token: str
    csrf_token: str
    access_expires_at: datetime
    refresh_expires_at: datetime


def hash_password(password: str) -> str:
    if len(password) < 12:
        raise ValueError("password must contain at least 12 characters")
    return password_hasher.hash(password)


def verify_password(password: str, encoded_hash: str) -> bool:
    try:
        return password_hasher.verify(encoded_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def password_needs_rehash(encoded_hash: str) -> bool:
    try:
        return password_hasher.check_needs_rehash(encoded_hash)
    except InvalidHashError:
        return True


def generate_opaque_token(bytes_count: int = 32) -> str:
    return secrets.token_urlsafe(bytes_count)


def hash_opaque_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def secure_equal(left: str, right: str) -> bool:
    return hmac.compare_digest(left.encode("utf-8"), right.encode("utf-8"))


def issue_token_pair(
    *,
    settings: Settings,
    user_id: uuid.UUID,
    tenant_id: uuid.UUID,
    session_id: uuid.UUID,
    token_version: int,
    now: datetime | None = None,
) -> TokenPair:
    issued_at = now or datetime.now(UTC)
    access_expires_at = issued_at + timedelta(minutes=settings.access_token_minutes)
    refresh_expires_at = issued_at + timedelta(days=settings.refresh_token_days)
    refresh_token = generate_opaque_token(48)
    csrf_token = generate_opaque_token(24)
    claims: dict[str, Any] = {
        "sub": str(user_id),
        "tid": str(tenant_id),
        "sid": str(session_id),
        "ver": token_version,
        "csrf": hash_opaque_token(csrf_token),
        "type": "access",
        "iat": issued_at,
        "nbf": issued_at,
        "exp": access_expires_at,
        "jti": str(uuid.uuid4()),
    }
    access_token = jwt.encode(
        claims,
        settings.jwt_secret.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )
    return TokenPair(
        access_token=access_token,
        refresh_token=refresh_token,
        csrf_token=csrf_token,
        access_expires_at=access_expires_at,
        refresh_expires_at=refresh_expires_at,
    )


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    claims = jwt.decode(
        token,
        settings.jwt_secret.get_secret_value(),
        algorithms=[settings.jwt_algorithm],
        options={"require": ["sub", "tid", "sid", "ver", "csrf", "type", "iat", "exp"]},
    )
    if claims.get("type") != "access":
        raise jwt.InvalidTokenError("unexpected token type")
    return claims
