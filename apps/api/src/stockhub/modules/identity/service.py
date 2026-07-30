import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.config import Settings
from stockhub.core.errors import AppError
from stockhub.core.security import (
    TokenPair,
    generate_opaque_token,
    hash_opaque_token,
    issue_token_pair,
    password_hasher,
    password_needs_rehash,
    verify_password,
)
from stockhub.modules.audit.service import record_audit
from stockhub.modules.identity.models import User, UserSession
from stockhub.modules.organization.models import Tenant

DUMMY_PASSWORD_HASH = password_hasher.hash(generate_opaque_token())
MAX_LOGIN_FAILURES = 5
LOCKOUT_MINUTES = 15


class AuthenticatedSession:
    def __init__(self, user: User, token_pair: TokenPair) -> None:
        self.user = user
        self.token_pair = token_pair


async def authenticate(
    db: AsyncSession,
    *,
    settings: Settings,
    tenant_slug: str,
    email: str,
    password: str,
    device_id: str,
    ip_address: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> AuthenticatedSession:
    now = datetime.now(UTC)
    row = await db.execute(
        select(User)
        .join(Tenant, Tenant.id == User.tenant_id)
        .where(
            Tenant.slug == tenant_slug,
            Tenant.status == "active",
            Tenant.deleted_at.is_(None),
            User.email == email.lower(),
            User.deleted_at.is_(None),
        )
        .with_for_update()
    )
    user = row.scalar_one_or_none()
    valid_password = verify_password(password, user.password_hash if user else DUMMY_PASSWORD_HASH)
    if user is None or not valid_password:
        if user is not None:
            user.failed_login_count += 1
            if user.failed_login_count >= MAX_LOGIN_FAILURES:
                user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
                user.status = "locked"
            record_audit(
                db,
                tenant_id=user.tenant_id,
                actor_id=user.id,
                action="auth.login",
                resource_type="session",
                resource_id=None,
                outcome="denied",
                request_id=request_id,
                ip_address=ip_address,
                details={"reason": "invalid_credentials"},
            )
            await db.commit()
        raise AppError(code="INVALID_CREDENTIALS", message="Invalid credentials.", status_code=401)

    if user.locked_until and user.locked_until > now:
        raise AppError(
            code="ACCOUNT_LOCKED", message="The account is temporarily locked.", status_code=423
        )
    if user.status not in {"active", "locked"} or user.email_verified_at is None:
        raise AppError(
            code="ACCOUNT_UNAVAILABLE", message="The account is unavailable.", status_code=403
        )

    if password_needs_rehash(user.password_hash):
        user.password_hash = password_hasher.hash(password)
    user.failed_login_count = 0
    user.locked_until = None
    user.status = "active"
    user.last_login_at = now

    session_id = uuid.uuid4()
    pair = issue_token_pair(
        settings=settings,
        user_id=user.id,
        tenant_id=user.tenant_id,
        session_id=session_id,
        token_version=user.token_version,
        now=now,
    )
    db.add(
        UserSession(
            id=session_id,
            tenant_id=user.tenant_id,
            user_id=user.id,
            family_id=uuid.uuid4(),
            refresh_token_hash=hash_opaque_token(pair.refresh_token),
            device_id=device_id,
            ip_address=ip_address,
            user_agent=user_agent,
            expires_at=pair.refresh_expires_at,
            last_used_at=now,
        )
    )
    record_audit(
        db,
        tenant_id=user.tenant_id,
        actor_id=user.id,
        action="auth.login",
        resource_type="session",
        resource_id=str(session_id),
        outcome="success",
        request_id=request_id,
        ip_address=ip_address,
        details={"device_id": device_id},
    )
    await db.commit()
    return AuthenticatedSession(user, pair)


async def rotate_refresh_token(
    db: AsyncSession,
    *,
    settings: Settings,
    refresh_token: str,
    ip_address: str | None,
    user_agent: str | None,
    request_id: str | None,
) -> AuthenticatedSession:
    now = datetime.now(UTC)
    token_hash = hash_opaque_token(refresh_token)
    row = await db.execute(
        select(UserSession, User)
        .join(User, User.id == UserSession.user_id)
        .where(UserSession.refresh_token_hash == token_hash)
        .with_for_update()
    )
    result = row.one_or_none()
    if result is None:
        raise AppError(
            code="INVALID_REFRESH_TOKEN", message="The refresh token is invalid.", status_code=401
        )
    old_session, user = result
    if old_session.revoked_at is not None:
        await db.execute(
            update(UserSession)
            .where(UserSession.family_id == old_session.family_id, UserSession.revoked_at.is_(None))
            .values(revoked_at=now, revoke_reason="refresh_token_reuse")
        )
        record_audit(
            db,
            tenant_id=user.tenant_id,
            actor_id=user.id,
            action="auth.refresh_reuse",
            resource_type="session_family",
            resource_id=str(old_session.family_id),
            outcome="denied",
            request_id=request_id,
            ip_address=ip_address,
        )
        await db.commit()
        raise AppError(
            code="REFRESH_TOKEN_REUSED", message="The session has been revoked.", status_code=401
        )
    if old_session.expires_at <= now or user.status != "active":
        old_session.revoked_at = now
        old_session.revoke_reason = "expired_or_inactive"
        await db.commit()
        raise AppError(
            code="INVALID_REFRESH_TOKEN", message="The refresh token is invalid.", status_code=401
        )

    new_session_id = uuid.uuid4()
    pair = issue_token_pair(
        settings=settings,
        user_id=user.id,
        tenant_id=user.tenant_id,
        session_id=new_session_id,
        token_version=user.token_version,
        now=now,
    )
    new_session = UserSession(
        id=new_session_id,
        tenant_id=user.tenant_id,
        user_id=user.id,
        family_id=old_session.family_id,
        refresh_token_hash=hash_opaque_token(pair.refresh_token),
        device_id=old_session.device_id,
        ip_address=ip_address,
        user_agent=user_agent,
        expires_at=pair.refresh_expires_at,
        last_used_at=now,
    )
    db.add(new_session)
    await db.flush()
    old_session.revoked_at = now
    old_session.revoke_reason = "rotated"
    old_session.replaced_by_id = new_session.id
    record_audit(
        db,
        tenant_id=user.tenant_id,
        actor_id=user.id,
        action="auth.refresh",
        resource_type="session",
        resource_id=str(new_session.id),
        outcome="success",
        request_id=request_id,
        ip_address=ip_address,
    )
    await db.commit()
    return AuthenticatedSession(user, pair)
