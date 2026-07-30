import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.modules.platform.models import OutboxEvent


def add_outbox_event(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    event_type: str,
    aggregate_type: str,
    aggregate_id: uuid.UUID,
    aggregate_version: int,
    payload: dict[str, Any],
    correlation_id: str | None,
    branch_id: uuid.UUID | None = None,
) -> OutboxEvent:
    event = OutboxEvent(
        tenant_id=tenant_id,
        branch_id=branch_id,
        event_type=event_type,
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        aggregate_version=aggregate_version,
        payload=payload,
        correlation_id=correlation_id,
    )
    db.add(event)
    return event
