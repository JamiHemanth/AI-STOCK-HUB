# ruff: noqa: E501

import asyncio
import html
import logging
import smtplib
import ssl
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from email.message import EmailMessage
from urllib.parse import quote

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.config import Settings, get_settings
from stockhub.core.database import SessionFactory
from stockhub.core.security import generate_opaque_token, hash_opaque_token
from stockhub.modules.catalog.models import Product
from stockhub.modules.identity.models import User
from stockhub.modules.inventory.models import InventoryBalance, ProductRequest
from stockhub.modules.notification.models import (
    ApprovalActionToken,
    LowStockAlert,
    NotificationDelivery,
)
from stockhub.modules.organization.models import Branch

PRODUCT_REQUEST_APPROVAL = "product_request_approval"
logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ProductRequestEmailContext:
    product_name: str
    sku: str | None
    quantity: Decimal
    priority: str
    reason: str
    branch_code: str
    branch_name: str
    requester_name: str
    requested_at: datetime


@dataclass(frozen=True, slots=True)
class LowStockEmailItem:
    branch_code: str
    branch_name: str
    product_name: str
    sku: str
    available_quantity: Decimal
    threshold: Decimal
    detected_at: datetime


def _safe_subject(value: str) -> str:
    return " ".join(value.replace("\r", " ").replace("\n", " ").split())[:255]


def _display_quantity(value: Decimal) -> str:
    rendered = f"{value:f}"
    return rendered.rstrip("0").rstrip(".") if "." in rendered else rendered


def build_low_stock_email(
    items: list[LowStockEmailItem],
    inventory_url: str,
) -> tuple[str, str]:
    branch_count = len({(item.branch_code, item.branch_name) for item in items})
    text_lines = [
        "StockHub low-stock alert",
        "",
        f"{len(items)} product(s) are at or below their low-stock threshold "
        f"across {branch_count} branch(es).",
        "",
    ]
    html_rows: list[str] = []
    for item in items:
        text_lines.append(
            f"{item.branch_name} ({item.branch_code}) | {item.product_name} "
            f"[{item.sku}] | Available {_display_quantity(item.available_quantity)} "
            f"| Threshold {_display_quantity(item.threshold)}"
        )
        html_rows.append(
            "<tr>"
            f'<td style="padding:12px;border-top:1px solid #342722">'
            f"<strong>{html.escape(item.product_name)}</strong><br>"
            f'<span style="color:#9e8f89">{html.escape(item.sku)}</span></td>'
            f'<td style="padding:12px;border-top:1px solid #342722">'
            f"{html.escape(item.branch_name)}<br>"
            f'<span style="color:#9e8f89">{html.escape(item.branch_code)}</span></td>'
            f'<td style="padding:12px;border-top:1px solid #342722;text-align:right;'
            f'color:#ff9b7f;font-weight:800">'
            f"{html.escape(_display_quantity(item.available_quantity))}</td>"
            f'<td style="padding:12px;border-top:1px solid #342722;text-align:right">'
            f"{html.escape(_display_quantity(item.threshold))}</td>"
            "</tr>"
        )
    text_lines.extend(
        [
            "",
            f"Open inventory: {inventory_url}",
            "",
            "This is an informational alert. Opening the link does not change stock.",
        ]
    )
    safe_url = html.escape(inventory_url, quote=True)
    html_body = f"""\
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>StockHub low-stock alert</title>
  </head>
  <body style="margin:0;background:#0b0807;color:#f8f3f0;font-family:Arial,sans-serif">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0"
      style="background:#0b0807;padding:28px 12px">
      <tr><td align="center">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0"
          style="max-width:720px;background:#171110;border:1px solid #3b2a25;border-radius:22px;overflow:hidden">
          <tr><td style="padding:28px;background:linear-gradient(135deg,#4b1b10,#20100c)">
            <div style="font-size:13px;font-weight:800;letter-spacing:.16em;color:#ff9b7f">STOCKHUB</div>
            <h1 style="margin:12px 0 6px;font-size:28px;line-height:1.2">Low-stock alert</h1>
            <p style="margin:0;color:#cbbcb6;font-size:14px">
              {len(items)} product(s) across {branch_count} branch(es) need attention
            </p>
          </td></tr>
          <tr><td style="padding:18px 20px 28px">
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0"
              style="border-collapse:collapse;font-size:13px">
              <tr style="color:#9e8f89;text-align:left">
                <th style="padding:12px">Product</th>
                <th style="padding:12px">Branch</th>
                <th style="padding:12px;text-align:right">Available</th>
                <th style="padding:12px;text-align:right">Threshold</th>
              </tr>
              {"".join(html_rows)}
            </table>
            <div style="text-align:center;margin:26px 0 16px">
              <a href="{safe_url}" style="display:inline-block;padding:14px 24px;border-radius:12px;background:#ff4c1f;color:#fff;text-decoration:none;font-weight:800">
                Open branch inventory
              </a>
            </div>
            <p style="margin:0;color:#9e8f89;font-size:12px;line-height:1.6">
              This is an informational alert. Opening the link never changes stock.
              Stock updates continue through StockHub's authorized inventory workflows.
            </p>
          </td></tr>
        </table>
      </td></tr>
    </table>
  </body>
</html>"""
    return "\n".join(text_lines), html_body


def build_product_request_email(
    context: ProductRequestEmailContext,
    approval_url: str,
) -> tuple[str, str]:
    product_name = html.escape(context.product_name)
    sku = html.escape(context.sku or "Not assigned")
    quantity = html.escape(_display_quantity(context.quantity))
    priority = html.escape(context.priority.title())
    reason = html.escape(context.reason)
    branch = html.escape(f"{context.branch_name} ({context.branch_code})")
    requester = html.escape(context.requester_name)
    requested_at = html.escape(context.requested_at.astimezone(UTC).strftime("%d %b %Y, %H:%M UTC"))
    safe_url = html.escape(approval_url, quote=True)
    text_body = (
        "StockHub product request approval\n\n"
        f"Branch: {context.branch_name} ({context.branch_code})\n"
        f"Requested by: {context.requester_name}\n"
        f"Product: {context.product_name}\n"
        f"SKU: {context.sku or 'Not assigned'}\n"
        f"Quantity: {_display_quantity(context.quantity)}\n"
        f"Priority: {context.priority.title()}\n"
        f"Reason: {context.reason}\n\n"
        f"Review securely in StockHub: {approval_url}\n\n"
        "Opening the link does not approve or change stock. Sign in as an administrator "
        "and explicitly confirm a decision."
    )
    html_body = f"""\
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>StockHub approval request</title>
  </head>
  <body style="margin:0;background:#0b0807;color:#f8f3f0;font-family:Arial,sans-serif">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0"
      style="background:#0b0807;padding:28px 12px">
      <tr><td align="center">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0"
          style="max-width:620px;background:#171110;border:1px solid #3b2a25;border-radius:22px;overflow:hidden">
          <tr><td style="padding:28px;background:linear-gradient(135deg,#4b1b10,#20100c)">
            <div style="font-size:13px;font-weight:800;letter-spacing:.16em;color:#ff9b7f">STOCKHUB</div>
            <h1 style="margin:12px 0 6px;font-size:28px;line-height:1.2">Branch stock request</h1>
            <p style="margin:0;color:#cbbcb6;font-size:14px">Administrator review required</p>
          </td></tr>
          <tr><td style="padding:28px">
            <table role="presentation" width="100%" cellspacing="0" cellpadding="0"
              style="border-collapse:collapse;font-size:14px">
              <tr><td style="padding:9px 0;color:#9e8f89">Branch</td><td style="padding:9px 0;text-align:right;font-weight:700">{branch}</td></tr>
              <tr><td style="padding:9px 0;color:#9e8f89">Requested by</td><td style="padding:9px 0;text-align:right;font-weight:700">{requester}</td></tr>
              <tr><td style="padding:9px 0;color:#9e8f89">Product</td><td style="padding:9px 0;text-align:right;font-weight:700">{product_name}</td></tr>
              <tr><td style="padding:9px 0;color:#9e8f89">SKU</td><td style="padding:9px 0;text-align:right">{sku}</td></tr>
              <tr><td style="padding:9px 0;color:#9e8f89">Quantity</td><td style="padding:9px 0;text-align:right;font-weight:700">{quantity}</td></tr>
              <tr><td style="padding:9px 0;color:#9e8f89">Priority</td><td style="padding:9px 0;text-align:right;color:#ff9b7f;font-weight:700">{priority}</td></tr>
              <tr><td style="padding:9px 0;color:#9e8f89">Requested</td><td style="padding:9px 0;text-align:right">{requested_at}</td></tr>
            </table>
            <div style="margin:20px 0;padding:16px;border-radius:14px;background:#211915;color:#d9ccc6;font-size:14px;line-height:1.6">
              <strong style="color:#fff">Reason</strong><br>{reason}
            </div>
            <div style="text-align:center;margin:26px 0">
              <a href="{safe_url}" style="display:inline-block;padding:14px 24px;border-radius:12px;background:#ff4c1f;color:#fff;text-decoration:none;font-weight:800">
                Review securely in StockHub
              </a>
            </div>
            <p style="margin:0;color:#9e8f89;font-size:12px;line-height:1.6">
              This link is short-lived and single-use. Opening it never changes stock.
              An authenticated administrator must explicitly approve or reject the request.
            </p>
          </td></tr>
        </table>
      </td></tr>
    </table>
  </body>
</html>"""
    return text_body, html_body


def queue_product_request_approval_email(
    db: AsyncSession,
    *,
    item: ProductRequest,
    settings: Settings | None = None,
) -> NotificationDelivery | None:
    config = settings or get_settings()
    if not config.notification_email_enabled or not config.notification_approval_email:
        return None
    try:
        recipient = validate_email(
            config.notification_approval_email,
            check_deliverability=False,
        ).normalized
    except EmailNotValidError:
        return None
    delivery = NotificationDelivery(
        tenant_id=item.tenant_id,
        product_request_id=item.id,
        kind=PRODUCT_REQUEST_APPROVAL,
        recipient=recipient,
        subject=_safe_subject(f"Stock request approval: {item.product_name}"),
        status="pending",
        attempts=0,
        next_attempt_at=datetime.now(UTC),
    )
    db.add(delivery)
    return delivery


def enqueue_notification_task(task_name: str) -> bool:
    try:
        from stockhub.worker import celery_app

        celery_app.send_task(task_name)
        return True
    except Exception:
        logger.warning("Could not enqueue notification task %s", task_name, exc_info=True)
        return False


def enqueue_approval_email_delivery() -> bool:
    return enqueue_notification_task("stockhub.deliver_notification_emails")


def enqueue_low_stock_processing() -> bool:
    return enqueue_notification_task("stockhub.process_low_stock_alerts")


def _send_smtp_message(
    settings: Settings,
    *,
    recipient: str,
    subject: str,
    text_body: str,
    html_body: str,
) -> None:
    if not settings.smtp_host:
        raise RuntimeError("SMTP host is not configured")
    message = EmailMessage()
    message["Subject"] = _safe_subject(subject)
    message["From"] = settings.smtp_from_email
    message["To"] = recipient
    message.set_content(text_body)
    message.add_alternative(html_body, subtype="html")
    with smtplib.SMTP(
        settings.smtp_host,
        settings.smtp_port,
        timeout=settings.smtp_timeout_seconds,
    ) as client:
        client.ehlo()
        if settings.smtp_use_tls:
            client.starttls(context=ssl.create_default_context())
            client.ehlo()
        if settings.smtp_username:
            if settings.smtp_password is None:
                raise RuntimeError("SMTP password is not configured")
            client.login(
                settings.smtp_username,
                settings.smtp_password.get_secret_value(),
            )
        client.send_message(message)


async def _delivery_ids(batch_size: int, settings: Settings) -> list[uuid.UUID]:
    now = datetime.now(UTC)
    async with SessionFactory() as db:
        return list(
            (
                await db.scalars(
                    select(NotificationDelivery.id)
                    .where(
                        NotificationDelivery.kind == PRODUCT_REQUEST_APPROVAL,
                        NotificationDelivery.status.in_(("pending", "failed")),
                        NotificationDelivery.attempts < settings.notification_max_attempts,
                        NotificationDelivery.next_attempt_at <= now,
                    )
                    .order_by(NotificationDelivery.next_attempt_at)
                    .limit(batch_size)
                )
            ).all()
        )


async def _deliver_one(delivery_id: uuid.UUID, settings: Settings) -> bool:
    now = datetime.now(UTC)
    async with SessionFactory() as db:
        delivery = await db.scalar(
            select(NotificationDelivery)
            .where(NotificationDelivery.id == delivery_id)
            .with_for_update(skip_locked=True)
        )
        if (
            delivery is None
            or delivery.status not in {"pending", "failed"}
            or delivery.attempts >= settings.notification_max_attempts
            or delivery.next_attempt_at > now
        ):
            return False
        row = (
            await db.execute(
                select(ProductRequest, Branch.code, Branch.name, User.display_name)
                .join(Branch, Branch.id == ProductRequest.branch_id)
                .join(User, User.id == ProductRequest.requested_by)
                .where(
                    ProductRequest.id == delivery.product_request_id,
                    ProductRequest.tenant_id == delivery.tenant_id,
                )
            )
        ).one_or_none()
        if row is None or row[0].status != "requested":
            delivery.status = "cancelled"
            delivery.last_error = None
            await db.commit()
            return False
        item, branch_code, branch_name, requester_name = row
        raw_token = generate_opaque_token(32)
        token = ApprovalActionToken(
            tenant_id=delivery.tenant_id,
            product_request_id=item.id,
            delivery_id=delivery.id,
            token_hash=hash_opaque_token(raw_token),
            intended_email=delivery.recipient,
            expires_at=now + timedelta(minutes=settings.approval_token_minutes),
            created_at=now,
        )
        db.add(token)
        delivery.status = "sending"
        delivery.attempts += 1
        delivery.last_error = None
        approval_url = (
            f"{settings.public_web_url.rstrip('/')}/approval-actions/{quote(raw_token, safe='')}"
        )
        text_body, html_body = build_product_request_email(
            ProductRequestEmailContext(
                product_name=item.product_name,
                sku=item.sku,
                quantity=item.quantity,
                priority=item.priority,
                reason=item.reason,
                branch_code=branch_code,
                branch_name=branch_name,
                requester_name=requester_name,
                requested_at=item.created_at,
            ),
            approval_url,
        )
        try:
            await asyncio.to_thread(
                _send_smtp_message,
                settings,
                recipient=delivery.recipient,
                subject=delivery.subject,
                text_body=text_body,
                html_body=html_body,
            )
        except Exception as exc:
            token.revoked_at = datetime.now(UTC)
            delivery.status = "failed"
            delivery.last_error = _safe_subject(str(exc))[:500]
            delay_minutes = min(2 ** max(delivery.attempts - 1, 0), 60)
            delivery.next_attempt_at = datetime.now(UTC) + timedelta(minutes=delay_minutes)
            await db.commit()
            return False
        delivery.status = "sent"
        delivery.sent_at = datetime.now(UTC)
        await db.commit()
        return True


async def deliver_pending_approval_emails(batch_size: int = 25) -> int:
    settings = get_settings()
    if (
        not settings.notification_email_enabled
        or not settings.notification_approval_email
        or not settings.smtp_host
    ):
        return 0
    delivered = 0
    for delivery_id in await _delivery_ids(batch_size, settings):
        delivered += int(await _deliver_one(delivery_id, settings))
    return delivered


def _notification_recipient(settings: Settings) -> str | None:
    if not settings.notification_email_enabled or not settings.notification_approval_email:
        return None
    try:
        return validate_email(
            settings.notification_approval_email,
            check_deliverability=False,
        ).normalized
    except EmailNotValidError:
        return None


async def refresh_low_stock_alerts(settings: Settings | None = None) -> int:
    config = settings or get_settings()
    recipient = _notification_recipient(config)
    if recipient is None:
        return 0
    now = datetime.now(UTC)
    available = func.coalesce(
        func.sum(
            case(
                (
                    InventoryBalance.condition == "available",
                    InventoryBalance.on_hand - InventoryBalance.reserved,
                ),
                else_=Decimal("0"),
            )
        ),
        Decimal("0"),
    )
    async with SessionFactory() as db:
        balance_rows = (
            await db.execute(
                select(
                    InventoryBalance.tenant_id,
                    InventoryBalance.branch_id,
                    InventoryBalance.product_id,
                    available.label("available"),
                )
                .join(Branch, Branch.id == InventoryBalance.branch_id)
                .join(Product, Product.id == InventoryBalance.product_id)
                .where(
                    Branch.status == "active",
                    Branch.deleted_at.is_(None),
                    Product.is_active.is_(True),
                    Product.deleted_at.is_(None),
                )
                .group_by(
                    InventoryBalance.tenant_id,
                    InventoryBalance.branch_id,
                    InventoryBalance.product_id,
                )
            )
        ).all()
        low_balances = {
            (tenant_id, branch_id, product_id): Decimal(quantity)
            for tenant_id, branch_id, product_id, quantity in balance_rows
            if Decimal(quantity) <= config.low_stock_threshold
        }
        active_alerts = list(
            (
                await db.scalars(
                    select(LowStockAlert)
                    .where(LowStockAlert.resolved_at.is_(None))
                    .with_for_update()
                )
            ).all()
        )
        for alert in active_alerts:
            key = (alert.tenant_id, alert.branch_id, alert.product_id)
            quantity = low_balances.pop(key, None)
            if quantity is None:
                alert.resolved_at = now
                if alert.status in {"pending", "sending", "failed"}:
                    alert.status = "cancelled"
                continue
            alert.available_quantity = quantity
        for (tenant_id, branch_id, product_id), quantity in low_balances.items():
            db.add(
                LowStockAlert(
                    tenant_id=tenant_id,
                    branch_id=branch_id,
                    product_id=product_id,
                    recipient=recipient,
                    available_quantity=quantity,
                    threshold=config.low_stock_threshold,
                    status="pending",
                    attempts=0,
                    next_attempt_at=now,
                    first_detected_at=now,
                )
            )
        await db.commit()
        return len(low_balances)


async def _pending_low_stock_groups(
    settings: Settings,
    group_limit: int = 10,
) -> list[tuple[uuid.UUID, str]]:
    now = datetime.now(UTC)
    async with SessionFactory() as db:
        rows = (
            await db.execute(
                select(LowStockAlert.tenant_id, LowStockAlert.recipient)
                .where(
                    LowStockAlert.resolved_at.is_(None),
                    LowStockAlert.status.in_(("pending", "failed")),
                    LowStockAlert.attempts < settings.notification_max_attempts,
                    LowStockAlert.next_attempt_at <= now,
                )
                .distinct()
                .limit(group_limit)
            )
        ).all()
        return [(tenant_id, recipient) for tenant_id, recipient in rows]


async def _deliver_low_stock_group(
    tenant_id: uuid.UUID,
    recipient: str,
    settings: Settings,
    batch_size: int,
) -> int:
    now = datetime.now(UTC)
    async with SessionFactory() as db:
        rows = (
            await db.execute(
                select(
                    LowStockAlert,
                    Branch.code,
                    Branch.name,
                    Product.name,
                    Product.sku,
                )
                .join(Branch, Branch.id == LowStockAlert.branch_id)
                .join(Product, Product.id == LowStockAlert.product_id)
                .where(
                    LowStockAlert.tenant_id == tenant_id,
                    LowStockAlert.recipient == recipient,
                    LowStockAlert.resolved_at.is_(None),
                    LowStockAlert.status.in_(("pending", "failed")),
                    LowStockAlert.attempts < settings.notification_max_attempts,
                    LowStockAlert.next_attempt_at <= now,
                )
                .order_by(Branch.name, Product.name)
                .limit(batch_size)
                .with_for_update(of=LowStockAlert, skip_locked=True)
            )
        ).all()
        if not rows:
            return 0
        email_items = [
            LowStockEmailItem(
                branch_code=branch_code,
                branch_name=branch_name,
                product_name=product_name,
                sku=sku,
                available_quantity=alert.available_quantity,
                threshold=alert.threshold,
                detected_at=alert.first_detected_at,
            )
            for alert, branch_code, branch_name, product_name, sku in rows
        ]
        branch_count = len({item.branch_code for item in email_items})
        subject = _safe_subject(
            f"Low-stock alert: {len(email_items)} item(s) across {branch_count} branch(es)"
        )
        inventory_url = f"{settings.public_web_url.rstrip('/')}/inventory"
        text_body, html_body = build_low_stock_email(email_items, inventory_url)
        for alert, *_details in rows:
            alert.status = "sending"
            alert.attempts += 1
            alert.last_error = None
        try:
            await asyncio.to_thread(
                _send_smtp_message,
                settings,
                recipient=recipient,
                subject=subject,
                text_body=text_body,
                html_body=html_body,
            )
        except Exception as exc:
            retry_at = datetime.now(UTC) + timedelta(
                minutes=min(2 ** max(rows[0][0].attempts - 1, 0), 60)
            )
            error = _safe_subject(str(exc))[:500]
            for alert, *_details in rows:
                alert.status = "failed"
                alert.last_error = error
                alert.next_attempt_at = retry_at
            await db.commit()
            return 0
        sent_at = datetime.now(UTC)
        for alert, *_details in rows:
            alert.status = "sent"
            alert.sent_at = sent_at
        await db.commit()
        return len(rows)


async def process_low_stock_alerts(batch_size: int = 100) -> int:
    settings = get_settings()
    if _notification_recipient(settings) is None or not settings.smtp_host:
        return 0
    await refresh_low_stock_alerts(settings)
    delivered = 0
    for tenant_id, recipient in await _pending_low_stock_groups(settings):
        delivered += await _deliver_low_stock_group(
            tenant_id,
            recipient,
            settings,
            batch_size,
        )
    return delivered
