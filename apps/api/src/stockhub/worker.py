import asyncio
import json
from datetime import UTC, datetime

from celery import Celery  # type: ignore[import-untyped]
from sqlalchemy import select

from stockhub.core.config import get_settings
from stockhub.core.database import SessionFactory
from stockhub.core.redis import redis_client
from stockhub.modules.notification.service import (
    deliver_pending_approval_emails,
    process_low_stock_alerts,
)
from stockhub.modules.organization import models as organization_models  # noqa: F401
from stockhub.modules.platform.models import OutboxEvent

settings = get_settings()
celery_app = Celery("stockhub", broker=settings.redis_url, backend=settings.redis_url)
worker_event_loop = asyncio.new_event_loop()
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    timezone="UTC",
    beat_schedule={
        "publish-outbox": {
            "task": "stockhub.publish_outbox",
            "schedule": 1.0,
        },
        "deliver-notification-emails": {
            "task": "stockhub.deliver_notification_emails",
            "schedule": 15.0,
        },
        "process-low-stock-alerts": {
            "task": "stockhub.process_low_stock_alerts",
            "schedule": 60.0,
        },
    },
)


async def _publish_outbox_batch(batch_size: int = 100) -> int:
    published = 0
    async with SessionFactory() as db:
        events = list(
            (
                await db.scalars(
                    select(OutboxEvent)
                    .where(OutboxEvent.published_at.is_(None))
                    .order_by(OutboxEvent.occurred_at)
                    .limit(batch_size)
                    .with_for_update(skip_locked=True)
                )
            ).all()
        )
        for event in events:
            envelope = {
                "id": str(event.id),
                "type": event.event_type,
                "tenant_id": str(event.tenant_id),
                "aggregate": {
                    "type": event.aggregate_type,
                    "id": str(event.aggregate_id),
                    "version": event.aggregate_version,
                },
                "schema_version": event.schema_version,
                "occurred_at": event.occurred_at.isoformat(),
                "correlation_id": event.correlation_id,
                "payload": event.payload,
            }
            event.attempts += 1
            await redis_client.publish(
                f"stockhub:events:{event.tenant_id}",
                json.dumps(envelope, separators=(",", ":")),
            )
            event.published_at = datetime.now(UTC)
            published += 1
        await db.commit()
    return published


@celery_app.task(name="stockhub.publish_outbox")  # type: ignore[untyped-decorator]
def publish_outbox() -> int:
    return worker_event_loop.run_until_complete(_publish_outbox_batch())


@celery_app.task(name="stockhub.deliver_notification_emails")  # type: ignore[untyped-decorator]
def deliver_notification_emails() -> int:
    return worker_event_loop.run_until_complete(deliver_pending_approval_emails())


@celery_app.task(name="stockhub.process_low_stock_alerts")  # type: ignore[untyped-decorator]
def process_low_stock_alerts_task() -> int:
    return worker_event_loop.run_until_complete(process_low_stock_alerts())
