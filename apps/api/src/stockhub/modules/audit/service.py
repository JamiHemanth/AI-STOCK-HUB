import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.modules.audit.models import AuditLog


def record_audit(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    actor_id: uuid.UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | None,
    outcome: str,
    request_id: str | None,
    ip_address: str | None,
    branch_id: uuid.UUID | None = None,
    actor_assignment_id: uuid.UUID | None = None,
    permission_code: str | None = None,
    correlation_id: str | None = None,
    reason_code: str | None = None,
    policy_version: int | None = None,
    before_data: dict[str, Any] | None = None,
    after_data: dict[str, Any] | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    event = AuditLog(
        tenant_id=tenant_id,
        actor_id=actor_id,
        actor_assignment_id=actor_assignment_id,
        branch_id=branch_id,
        permission_code=permission_code,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        outcome=outcome,
        request_id=request_id,
        correlation_id=correlation_id or request_id,
        reason_code=reason_code,
        policy_version=policy_version,
        ip_address=ip_address,
        before_data=before_data,
        after_data=after_data,
        details=details or {},
    )
    db.add(event)
    return event
