import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import MagicMock

from sqlalchemy.ext.asyncio import AsyncSession
from stockhub.core.config import Settings
from stockhub.modules.inventory.models import ProductRequest
from stockhub.modules.notification.models import ApprovalActionToken
from stockhub.modules.notification.router import _token_status
from stockhub.modules.notification.service import (
    LowStockEmailItem,
    ProductRequestEmailContext,
    build_low_stock_email,
    build_product_request_email,
    queue_product_request_approval_email,
)


def settings(**overrides: object) -> Settings:
    return Settings(_env_file=None, **overrides)  # type: ignore[call-arg]


def product_request() -> ProductRequest:
    return ProductRequest(
        id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        branch_id=uuid.uuid4(),
        requested_by=uuid.uuid4(),
        product_id=uuid.uuid4(),
        product_name="Tablet",
        sku="TAB-01",
        quantity=Decimal("12"),
        priority="urgent",
        reason="Customer demand",
        status="requested",
    )


def test_html_email_escapes_request_data_and_uses_review_only_link() -> None:
    text_body, html_body = build_product_request_email(
        ProductRequestEmailContext(
            product_name="<script>alert('product')</script>",
            sku='SKU"><img src=x onerror=alert(1)>',
            quantity=Decimal("12.000000"),
            priority="urgent",
            reason="<b>unsafe reason</b>",
            branch_code="HQ",
            branch_name="Main & Central",
            requester_name="Manager <manager@example.com>",
            requested_at=datetime(2026, 7, 28, 8, 30, tzinfo=UTC),
        ),
        "https://stockhub.example.com/approval-actions/secure_token",
    )

    assert "<script>" not in html_body
    assert "<img" not in html_body
    assert "<b>unsafe" not in html_body
    assert "&lt;script&gt;" in html_body
    assert "Main &amp; Central" in html_body
    assert "Review securely in StockHub" in html_body
    assert "Opening the link does not approve or change stock" in text_body
    assert "https://stockhub.example.com/approval-actions/secure_token" in html_body


def test_notification_is_added_to_request_transaction_when_enabled() -> None:
    db = MagicMock(spec=AsyncSession)
    item = product_request()

    delivery = queue_product_request_approval_email(
        db,
        item=item,
        settings=settings(
            notification_email_enabled=True,
            notification_approval_email="sillacharan78@gmail.com",
        ),
    )

    assert delivery is not None
    assert delivery.product_request_id == item.id
    assert delivery.tenant_id == item.tenant_id
    assert delivery.recipient == "sillacharan78@gmail.com"
    assert delivery.status == "pending"
    db.add.assert_called_once_with(delivery)


def test_disabled_or_invalid_email_never_interrupts_product_request() -> None:
    db = MagicMock(spec=AsyncSession)
    item = product_request()

    assert (
        queue_product_request_approval_email(
            db,
            item=item,
            settings=settings(notification_email_enabled=False),
        )
        is None
    )
    assert (
        queue_product_request_approval_email(
            db,
            item=item,
            settings=settings(
                notification_email_enabled=True,
                notification_approval_email="not an email",
            ),
        )
        is None
    )
    db.add.assert_not_called()


def test_approval_token_is_short_lived_single_use_and_request_bound() -> None:
    now = datetime.now(UTC)
    item = product_request()
    token = ApprovalActionToken(
        tenant_id=item.tenant_id,
        product_request_id=item.id,
        delivery_id=uuid.uuid4(),
        token_hash="a" * 64,
        intended_email="admin@example.com",
        expires_at=now + timedelta(minutes=30),
        created_at=now,
    )

    assert _token_status(token, item, now) == "available"
    token.used_at = now
    assert _token_status(token, item, now) == "used"
    token.used_at = None
    token.expires_at = now - timedelta(seconds=1)
    assert _token_status(token, item, now) == "expired"
    token.expires_at = now + timedelta(minutes=30)
    item.status = "approved"
    assert _token_status(token, item, now) == "request_closed"


def test_low_stock_digest_escapes_data_and_preserves_whole_quantities() -> None:
    text_body, html_body = build_low_stock_email(
        [
            LowStockEmailItem(
                branch_code="HQ<script>",
                branch_name="Main & Central",
                product_name="<img src=x onerror=alert(1)>",
                sku="SAFE-01",
                available_quantity=Decimal("4.000000"),
                threshold=Decimal("10"),
                detected_at=datetime(2026, 7, 28, 8, 30, tzinfo=UTC),
            )
        ],
        "https://stockhub.example.com/inventory",
    )

    assert "<script>" not in html_body
    assert "<img" not in html_body
    assert "Main &amp; Central" in html_body
    assert "Threshold 10" in text_body
    assert "Available 4" in text_body
    assert "Open branch inventory" in html_body
    assert "Opening the link does not change stock" in text_body
