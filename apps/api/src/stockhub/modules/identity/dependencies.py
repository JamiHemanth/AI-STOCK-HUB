import uuid
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Annotated, Any

import jwt
from fastapi import Cookie, Depends, Header, Request
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.config import Settings, get_settings
from stockhub.core.database import get_db
from stockhub.core.errors import AppError
from stockhub.core.security import decode_access_token, hash_opaque_token, secure_equal
from stockhub.modules.access.models import AccessAssignment, Permission, Role, RolePermission
from stockhub.modules.identity.models import User, UserSession


@dataclass(frozen=True, slots=True)
class PermissionScope:
    assignment_id: uuid.UUID
    role_id: uuid.UUID
    branch_id: uuid.UUID | None
    permissions: frozenset[str]


@dataclass(frozen=True, slots=True)
class Principal:
    user_id: uuid.UUID
    tenant_id: uuid.UUID
    session_id: uuid.UUID
    display_name: str
    email: str
    permissions: frozenset[str]
    branch_ids: frozenset[uuid.UUID]
    permission_scopes: tuple[PermissionScope, ...]
    csrf_hash: str
    scope_all_branches: bool = False

    def can_access_branch(self, branch_id: uuid.UUID) -> bool:
        return self.scope_all_branches or branch_id in self.branch_ids

    def has_permission(self, code: str, branch_id: uuid.UUID | None = None) -> bool:
        for scope in self.permission_scopes:
            if code not in scope.permissions:
                continue
            if scope.branch_id is None or scope.branch_id == branch_id:
                return True
        return False

    def assignment_id_for(self, code: str, branch_id: uuid.UUID | None) -> uuid.UUID | None:
        for scope in self.permission_scopes:
            if code in scope.permissions and (
                scope.branch_id is None or scope.branch_id == branch_id
            ):
                return scope.assignment_id
        return None

    def scoped_to_permissions(self, *codes: str) -> "Principal":
        requested = frozenset(codes)
        matching = tuple(
            scope for scope in self.permission_scopes if not requested.isdisjoint(scope.permissions)
        )
        return replace(
            self,
            branch_ids=frozenset(
                scope.branch_id for scope in matching if scope.branch_id is not None
            ),
            scope_all_branches=any(scope.branch_id is None for scope in matching),
        )


async def get_current_principal(
    db: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    access_token: Annotated[str | None, Cookie(alias="stockhub_access")] = None,
) -> Principal:
    if not access_token:
        raise AppError(
            code="AUTHENTICATION_REQUIRED", message="Authentication is required.", status_code=401
        )
    try:
        claims: dict[str, Any] = decode_access_token(access_token, settings)
        user_id = uuid.UUID(claims["sub"])
        tenant_id = uuid.UUID(claims["tid"])
        session_id = uuid.UUID(claims["sid"])
    except (jwt.InvalidTokenError, ValueError, KeyError) as exc:
        raise AppError(
            code="INVALID_SESSION", message="The session is invalid.", status_code=401
        ) from exc

    row = await db.execute(
        select(User, UserSession)
        .join(UserSession, UserSession.user_id == User.id)
        .where(
            User.id == user_id,
            User.tenant_id == tenant_id,
            User.status == "active",
            User.deleted_at.is_(None),
            UserSession.id == session_id,
            UserSession.tenant_id == tenant_id,
            UserSession.revoked_at.is_(None),
        )
    )
    result = row.one_or_none()
    if result is None:
        raise AppError(
            code="INVALID_SESSION", message="The session is no longer active.", status_code=401
        )
    user, _session = result
    if user.token_version != int(claims["ver"]):
        raise AppError(
            code="INVALID_SESSION", message="The session is no longer active.", status_code=401
        )

    now = datetime.now(UTC)
    assignment_rows = (
        await db.execute(
            select(
                AccessAssignment.id,
                AccessAssignment.role_id,
                AccessAssignment.branch_id,
                Permission.code,
            )
            .join(Role, Role.id == AccessAssignment.role_id)
            .join(RolePermission, RolePermission.role_id == AccessAssignment.role_id)
            .join(Permission, Permission.id == RolePermission.permission_id)
            .where(
                AccessAssignment.user_id == user_id,
                AccessAssignment.tenant_id == tenant_id,
                AccessAssignment.status == "active",
                AccessAssignment.valid_from <= now,
                or_(
                    AccessAssignment.valid_until.is_(None),
                    AccessAssignment.valid_until > now,
                ),
                Role.tenant_id == tenant_id,
                Role.deleted_at.is_(None),
            )
        )
    ).all()
    scope_values: dict[uuid.UUID, tuple[uuid.UUID, uuid.UUID | None, set[str]]] = {}
    for assignment_id, role_id, branch_id, permission_code in assignment_rows:
        existing_scope = scope_values.get(assignment_id)
        if existing_scope is None:
            existing_scope = (role_id, branch_id, set())
            scope_values[assignment_id] = existing_scope
        existing_scope[2].add(permission_code)
    permission_scopes = tuple(
        PermissionScope(
            assignment_id=assignment_id,
            role_id=role_id,
            branch_id=branch_id,
            permissions=frozenset(scope_permissions),
        )
        for assignment_id, (role_id, branch_id, scope_permissions) in scope_values.items()
    )
    permissions = frozenset(
        permission for scope in permission_scopes for permission in scope.permissions
    )
    return Principal(
        user_id=user.id,
        tenant_id=user.tenant_id,
        session_id=session_id,
        display_name=user.display_name,
        email=user.email,
        permissions=permissions,
        branch_ids=frozenset(
            scope.branch_id for scope in permission_scopes if scope.branch_id is not None
        ),
        permission_scopes=permission_scopes,
        csrf_hash=str(claims["csrf"]),
        scope_all_branches=any(
            scope.branch_id is None and "branches.all" in scope.permissions
            for scope in permission_scopes
        ),
    )


async def require_csrf(
    request: Request,
    principal: Annotated[Principal, Depends(get_current_principal)],
    csrf_header: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
    csrf_cookie: Annotated[str | None, Cookie(alias="stockhub_csrf")] = None,
) -> Principal:
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return principal
    if not csrf_header or not csrf_cookie or not secure_equal(csrf_header, csrf_cookie):
        raise AppError(
            code="CSRF_VALIDATION_FAILED", message="CSRF validation failed.", status_code=403
        )
    if not secure_equal(hash_opaque_token(csrf_header), principal.csrf_hash):
        raise AppError(
            code="CSRF_VALIDATION_FAILED", message="CSRF validation failed.", status_code=403
        )
    return principal


def require_permission(code: str):  # type: ignore[no-untyped-def]
    async def permission_dependency(
        principal: Annotated[Principal, Depends(require_csrf)],
    ) -> Principal:
        if code not in principal.permissions:
            raise AppError(code="PERMISSION_DENIED", message="Permission denied.", status_code=403)
        return principal.scoped_to_permissions(code)

    return permission_dependency


def require_any_permission(*codes: str):  # type: ignore[no-untyped-def]
    async def permission_dependency(
        principal: Annotated[Principal, Depends(require_csrf)],
    ) -> Principal:
        if not any(code in principal.permissions for code in codes):
            raise AppError(code="PERMISSION_DENIED", message="Permission denied.", status_code=403)
        return principal.scoped_to_permissions(*codes)

    return permission_dependency
