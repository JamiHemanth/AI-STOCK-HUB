import asyncio
import json
import uuid
from datetime import UTC, datetime
from typing import Any

import jwt
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from sqlalchemy import or_, select

from stockhub.core.config import get_settings
from stockhub.core.database import SessionFactory
from stockhub.core.redis import redis_client
from stockhub.core.security import decode_access_token
from stockhub.modules.access.models import AccessAssignment, Permission, Role, RolePermission
from stockhub.modules.identity.models import User, UserSession

router = APIRouter(prefix="/realtime", tags=["Real-time"])


async def _authorize_socket(
    token: str,
) -> tuple[uuid.UUID, dict[uuid.UUID, set[str]], set[str]] | None:
    try:
        claims: dict[str, Any] = decode_access_token(token, get_settings())
        tenant_id = uuid.UUID(claims["tid"])
        user_id = uuid.UUID(claims["sub"])
        session_id = uuid.UUID(claims["sid"])
    except (jwt.InvalidTokenError, ValueError, KeyError):
        return None
    async with SessionFactory() as db:
        active = await db.scalar(
            select(User.id)
            .join(UserSession, UserSession.user_id == User.id)
            .where(
                User.id == user_id,
                User.tenant_id == tenant_id,
                User.status == "active",
                User.token_version == int(claims["ver"]),
                UserSession.id == session_id,
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > datetime.now(UTC),
            )
        )
        if active is None:
            return None
        now = datetime.now(UTC)
        rows = (
            await db.execute(
                select(AccessAssignment.branch_id, Permission.code)
                .join(Role, Role.id == AccessAssignment.role_id)
                .join(RolePermission, RolePermission.role_id == AccessAssignment.role_id)
                .join(Permission, Permission.id == RolePermission.permission_id)
                .where(
                    AccessAssignment.tenant_id == tenant_id,
                    AccessAssignment.user_id == user_id,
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
        branch_permissions: dict[uuid.UUID, set[str]] = {}
        company_permissions: set[str] = set()
        for branch_id, permission in rows:
            if branch_id is None:
                company_permissions.add(permission)
            else:
                branch_permissions.setdefault(branch_id, set()).add(permission)
        return tenant_id, branch_permissions, company_permissions


def _event_allowed(
    event: dict[str, Any],
    branch_permissions: dict[uuid.UUID, set[str]],
    company_permissions: set[str],
) -> bool:
    required_permission = event.get("required_permission")
    if required_permission is not None and required_permission in company_permissions:
        return True
    branch_value = event.get("payload", {}).get("branch_id")
    if branch_value is None:
        return False
    try:
        branch_id = uuid.UUID(branch_value)
    except ValueError:
        return False
    available = branch_permissions.get(branch_id, set())
    if required_permission is None:
        return bool(available) or "branches.all" in company_permissions
    return required_permission in available


@router.websocket("/ws")
async def realtime_socket(websocket: WebSocket) -> None:
    token = websocket.cookies.get("stockhub_access")
    if token is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    authorization = await _authorize_socket(token)
    if authorization is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    tenant_id, branch_permissions, company_permissions = authorization
    await websocket.accept()
    pubsub = redis_client.pubsub()
    await pubsub.subscribe(f"stockhub:events:{tenant_id}")
    try:
        await websocket.send_json({"type": "connection.ready", "tenant_id": str(tenant_id)})
        while True:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=20.0)
            if message is None:
                await websocket.send_json({"type": "heartbeat"})
                await asyncio.sleep(0)
                continue
            try:
                event = json.loads(message["data"])
            except (json.JSONDecodeError, TypeError):
                continue
            if _event_allowed(event, branch_permissions, company_permissions):
                await websocket.send_json(event)
    except (WebSocketDisconnect, RuntimeError):
        return
    finally:
        await pubsub.unsubscribe(f"stockhub:events:{tenant_id}")
        await pubsub.aclose()
