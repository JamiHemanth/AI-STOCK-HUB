import uuid
from decimal import Decimal
from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock

import pytest
from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession
from stockhub.core.errors import AppError
from stockhub.modules.catalog.models import Product
from stockhub.modules.identity.dependencies import PermissionScope, Principal
from stockhub.modules.inventory.models import ProductRequest
from stockhub.modules.inventory.router import create_adjustment
from stockhub.modules.inventory.schemas import InventoryAdjustment
from stockhub.modules.inventory.service import (
    AdjustmentResult,
    approve_product_request_stock,
)


def principal(*, branch_id: uuid.UUID | None, admin: bool) -> Principal:
    permissions = (
        frozenset({"inventory.adjust", "branches.all"})
        if admin
        else frozenset({"inventory.adjust"})
    )
    return Principal(
        user_id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        session_id=uuid.uuid4(),
        display_name="Inventory actor",
        email="inventory@example.com",
        permissions=permissions,
        branch_ids=frozenset({branch_id}) if branch_id else frozenset(),
        permission_scopes=(
            PermissionScope(
                assignment_id=uuid.uuid4(),
                role_id=uuid.uuid4(),
                branch_id=branch_id,
                permissions=permissions,
            ),
        ),
        csrf_hash="",
        scope_all_branches=admin,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("approved_quantity", "expected_quantity"),
    [
        (None, Decimal("37")),
        (Decimal("12"), Decimal("12")),
    ],
)
async def test_admin_approval_adds_allowed_quantity_once(
    monkeypatch: pytest.MonkeyPatch,
    approved_quantity: Decimal | None,
    expected_quantity: Decimal,
) -> None:
    branch_id = uuid.uuid4()
    product_id = uuid.uuid4()
    request_id = uuid.uuid4()
    movement_id = uuid.uuid4()
    location_id = uuid.uuid4()
    admin = principal(branch_id=None, admin=True)
    item = ProductRequest(
        id=request_id,
        tenant_id=admin.tenant_id,
        branch_id=branch_id,
        requested_by=uuid.uuid4(),
        product_id=product_id,
        product_name="Requested product",
        sku="REQ-001",
        quantity=Decimal("37"),
        priority="normal",
        reason="Branch demand",
        status="requested",
    )
    product = Product(
        id=product_id,
        tenant_id=admin.tenant_id,
        sku="APPROVED-001",
        name="Approved product",
        unit="each",
        selling_price=Decimal("125"),
        cost_price=Decimal("100"),
        margin_percent=Decimal("25"),
        tax_rate=Decimal("18"),
        track_lots=False,
        track_expiry=False,
        is_active=True,
        deleted_at=None,
    )
    db = AsyncMock(spec=AsyncSession)
    db.scalar.side_effect = [product, location_id]
    fake_result = AdjustmentResult(
        movement=cast(object, SimpleNamespace(id=movement_id)),
        balance=cast(object, SimpleNamespace()),
        replayed=False,
    )
    adjust = AsyncMock(return_value=fake_result)
    monkeypatch.setattr(
        "stockhub.modules.inventory.service.adjust_inventory",
        adjust,
    )

    result = await approve_product_request_stock(
        db,
        principal=admin,
        item=item,
        selected_product_id=None,
        approved_quantity=approved_quantity,
        request_id="approval-request-id",
        ip_address="127.0.0.1",
    )

    assert result is fake_result
    kwargs = adjust.await_args.kwargs
    assert kwargs["payload"].branch_id == branch_id
    assert kwargs["payload"].product_id == product_id
    assert kwargs["payload"].quantity == expected_quantity
    assert kwargs["payload"].direction == "in"
    assert kwargs["payload"].unit_cost == Decimal("100")
    assert kwargs["idempotency_key"] == f"product-request:{request_id}"
    assert kwargs["commit"] is False
    assert item.stock_movement_id == movement_id
    assert item.product_name == "Approved product"
    assert item.approved_quantity == expected_quantity


@pytest.mark.asyncio
async def test_non_admin_cannot_use_manual_adjustment_even_with_stale_permission() -> None:
    branch_id = uuid.uuid4()
    manager = principal(branch_id=branch_id, admin=False)

    with pytest.raises(AppError) as raised:
        await create_adjustment(
            payload=InventoryAdjustment(
                branch_id=branch_id,
                location_id=uuid.uuid4(),
                product_id=uuid.uuid4(),
                direction="in",
                quantity=Decimal("5"),
                unit_cost=Decimal("10"),
                reason="Direct manager receipt",
            ),
            request=cast(Request, None),
            db=cast(AsyncSession, None),
            principal=manager,
            idempotency_key="manager-direct-stock",
        )

    assert raised.value.code == "ADMIN_REQUIRED"


@pytest.mark.asyncio
async def test_admin_manual_inbound_requires_manager_request_approval() -> None:
    branch_id = uuid.uuid4()
    admin = principal(branch_id=None, admin=True)

    with pytest.raises(AppError) as raised:
        await create_adjustment(
            payload=InventoryAdjustment(
                branch_id=branch_id,
                location_id=uuid.uuid4(),
                product_id=uuid.uuid4(),
                direction="in",
                quantity=Decimal("5"),
                unit_cost=Decimal("10"),
                reason="Direct admin receipt",
            ),
            request=cast(Request, None),
            db=cast(AsyncSession, None),
            principal=admin,
            idempotency_key="admin-direct-stock",
        )

    assert raised.value.code == "PRODUCT_REQUEST_APPROVAL_REQUIRED"
