import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.errors import AppError
from stockhub.modules.audit.service import record_audit
from stockhub.modules.catalog.models import BranchProductPolicy, Product
from stockhub.modules.identity.dependencies import Principal
from stockhub.modules.inventory.models import InventoryBalance, ProductRequest, StockMovement
from stockhub.modules.inventory.schemas import InventoryAdjustment, ProductRequestUpdate
from stockhub.modules.platform.service import add_outbox_event
from stockhub.modules.warehouse.models import Location, Warehouse


class AdjustmentResult:
    def __init__(
        self, *, movement: StockMovement, balance: InventoryBalance, replayed: bool
    ) -> None:
        self.movement = movement
        self.balance = balance
        self.replayed = replayed


async def adjust_inventory(
    db: AsyncSession,
    *,
    principal: Principal,
    payload: InventoryAdjustment,
    idempotency_key: str,
    request_id: str,
    ip_address: str | None,
    commit: bool = True,
) -> AdjustmentResult:
    if not principal.can_access_branch(payload.branch_id):
        raise AppError(
            code="BRANCH_ACCESS_DENIED", message="Branch access denied.", status_code=403
        )

    existing = await db.scalar(
        select(StockMovement).where(
            StockMovement.tenant_id == principal.tenant_id,
            StockMovement.idempotency_key == idempotency_key,
        )
    )
    if existing is not None:
        location_id = existing.destination_location_id or existing.source_location_id
        balance = await db.scalar(
            select(InventoryBalance).where(
                InventoryBalance.tenant_id == principal.tenant_id,
                InventoryBalance.branch_id == existing.branch_id,
                InventoryBalance.location_id == location_id,
                InventoryBalance.product_id == existing.product_id,
                InventoryBalance.lot_key == existing.lot_key,
                InventoryBalance.condition
                == (existing.destination_condition or existing.source_condition),
            )
        )
        if balance is None:
            raise AppError(
                code="INVENTORY_REPLAY_INCONSISTENT",
                message="The prior operation exists but its balance cannot be resolved.",
                status_code=409,
            )
        return AdjustmentResult(movement=existing, balance=balance, replayed=True)

    product_exists = await db.scalar(
        select(Product.id).where(
            Product.id == payload.product_id,
            Product.tenant_id == principal.tenant_id,
            Product.is_active.is_(True),
            Product.deleted_at.is_(None),
        )
    )
    if product_exists is None:
        raise AppError(
            code="PRODUCT_NOT_FOUND", message="The product was not found.", status_code=404
        )
    policy_count, selected_policy_count = (
        await db.execute(
            select(
                func.count(BranchProductPolicy.id),
                func.count(BranchProductPolicy.id).filter(
                    BranchProductPolicy.branch_id == payload.branch_id,
                    BranchProductPolicy.is_available.is_(True),
                ),
            ).where(
                BranchProductPolicy.tenant_id == principal.tenant_id,
                BranchProductPolicy.product_id == payload.product_id,
            )
        )
    ).one()
    if policy_count and not selected_policy_count:
        raise AppError(
            code="PRODUCT_NOT_AVAILABLE_AT_BRANCH",
            message="This product is not available at the selected branch.",
            status_code=409,
        )

    location_branch = await db.scalar(
        select(Warehouse.branch_id)
        .join(Location, Location.warehouse_id == Warehouse.id)
        .where(
            Location.id == payload.location_id,
            Location.tenant_id == principal.tenant_id,
            Location.is_active.is_(True),
            Location.deleted_at.is_(None),
            Warehouse.tenant_id == principal.tenant_id,
            Warehouse.is_active.is_(True),
            Warehouse.deleted_at.is_(None),
        )
    )
    if location_branch != payload.branch_id:
        raise AppError(
            code="LOCATION_BRANCH_MISMATCH",
            message="The location does not belong to the selected branch.",
            status_code=409,
        )

    await db.execute(
        insert(InventoryBalance)
        .values(
            tenant_id=principal.tenant_id,
            branch_id=payload.branch_id,
            location_id=payload.location_id,
            product_id=payload.product_id,
            lot_key=payload.lot_key,
            condition=payload.condition,
            on_hand=Decimal("0"),
            reserved=Decimal("0"),
            average_cost=Decimal("0"),
            version=1,
        )
        .on_conflict_do_nothing(
            index_elements=[
                "tenant_id",
                "branch_id",
                "location_id",
                "product_id",
                "lot_key",
                "condition",
            ]
        )
    )
    balance = await db.scalar(
        select(InventoryBalance)
        .where(
            InventoryBalance.tenant_id == principal.tenant_id,
            InventoryBalance.branch_id == payload.branch_id,
            InventoryBalance.location_id == payload.location_id,
            InventoryBalance.product_id == payload.product_id,
            InventoryBalance.lot_key == payload.lot_key,
            InventoryBalance.condition == payload.condition,
        )
        .with_for_update()
    )
    if balance is None:
        raise AppError(
            code="INVENTORY_BALANCE_FAILED", message="Unable to resolve balance.", status_code=500
        )

    if payload.direction == "out":
        available = (
            balance.on_hand - balance.reserved
            if payload.condition == "available"
            else balance.on_hand
        )
        if available < payload.quantity:
            raise AppError(
                code="INSUFFICIENT_STOCK",
                message="There is not enough stock for this operation.",
                status_code=409,
                details=[{"available": str(available), "requested": str(payload.quantity)}],
            )
        balance.on_hand -= payload.quantity
    else:
        old_value = balance.on_hand * balance.average_cost
        new_value = payload.quantity * payload.unit_cost
        new_quantity = balance.on_hand + payload.quantity
        balance.on_hand = new_quantity
        if payload.condition == "available" and new_quantity > 0:
            balance.average_cost = (old_value + new_value) / new_quantity
    balance.version += 1

    movement = StockMovement(
        tenant_id=principal.tenant_id,
        branch_id=payload.branch_id,
        product_id=payload.product_id,
        source_location_id=payload.location_id if payload.direction == "out" else None,
        destination_location_id=payload.location_id if payload.direction == "in" else None,
        movement_type=f"adjustment_{payload.direction}",
        quantity=payload.quantity,
        unit_cost=payload.unit_cost if payload.direction == "in" else balance.average_cost,
        lot_key=payload.lot_key,
        source_condition=payload.condition if payload.direction == "out" else None,
        destination_condition=payload.condition if payload.direction == "in" else None,
        reason=payload.reason,
        source_document_type="manual_adjustment",
        source_document_id=None,
        actor_id=principal.user_id,
        idempotency_key=idempotency_key,
        correlation_id=request_id,
        occurred_at=datetime.now(UTC),
    )
    db.add(movement)
    await db.flush()
    record_audit(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="inventory.adjust",
        resource_type="stock_movement",
        resource_id=str(movement.id),
        outcome="success",
        request_id=request_id,
        ip_address=ip_address,
        branch_id=payload.branch_id,
        actor_assignment_id=principal.assignment_id_for("inventory.adjust", payload.branch_id),
        permission_code="inventory.adjust",
        correlation_id=request_id,
        details={
            "branch_id": str(payload.branch_id),
            "product_id": str(payload.product_id),
            "direction": payload.direction,
            "quantity": str(payload.quantity),
            "reason": payload.reason,
        },
    )
    add_outbox_event(
        db,
        tenant_id=principal.tenant_id,
        event_type="inventory.stock.changed.v1",
        aggregate_type="inventory_balance",
        aggregate_id=balance.id,
        aggregate_version=balance.version,
        payload={
            "balance_id": str(balance.id),
            "branch_id": str(balance.branch_id),
            "product_id": str(balance.product_id),
            "location_id": str(balance.location_id),
            "version": balance.version,
        },
        correlation_id=request_id,
        branch_id=balance.branch_id,
    )
    if commit:
        await db.commit()
    return AdjustmentResult(movement=movement, balance=balance, replayed=False)


async def approve_product_request_stock(
    db: AsyncSession,
    *,
    principal: Principal,
    item: ProductRequest,
    selected_product_id: uuid.UUID | None,
    approved_quantity: Decimal | None,
    request_id: str,
    ip_address: str | None,
) -> AdjustmentResult:
    fulfillment_quantity = approved_quantity or item.quantity
    if fulfillment_quantity > item.quantity:
        raise AppError(
            code="APPROVED_QUANTITY_EXCEEDS_REQUEST",
            message="Approved quantity cannot exceed the manager's requested quantity.",
            status_code=422,
        )
    product_id = item.product_id or selected_product_id
    if product_id is None:
        raise AppError(
            code="PRODUCT_SELECTION_REQUIRED",
            message="Create or select the catalog product before approving this request.",
            status_code=422,
        )
    product = await db.scalar(
        select(Product).where(
            Product.id == product_id,
            Product.tenant_id == principal.tenant_id,
            Product.is_active.is_(True),
            Product.deleted_at.is_(None),
        )
    )
    if product is None:
        raise AppError(
            code="PRODUCT_NOT_FOUND",
            message="The selected product was not found.",
            status_code=404,
        )
    location_id = await db.scalar(
        select(Location.id)
        .join(Warehouse, Warehouse.id == Location.warehouse_id)
        .where(
            Location.tenant_id == principal.tenant_id,
            Location.is_active.is_(True),
            Location.deleted_at.is_(None),
            Warehouse.tenant_id == principal.tenant_id,
            Warehouse.branch_id == item.branch_id,
            Warehouse.is_active.is_(True),
            Warehouse.deleted_at.is_(None),
        )
        .order_by(Warehouse.is_default.desc(), Location.created_at, Location.id)
    )
    if location_id is None:
        raise AppError(
            code="BRANCH_LOCATION_NOT_FOUND",
            message="The requested branch has no active inventory location.",
            status_code=409,
        )
    if product.cost_price <= 0:
        raise AppError(
            code="PRODUCT_COST_REQUIRED",
            message="Set a positive product cost before approving stock.",
            status_code=422,
        )
    result = await adjust_inventory(
        db,
        principal=principal,
        payload=InventoryAdjustment(
            branch_id=item.branch_id,
            location_id=location_id,
            product_id=product.id,
            direction="in",
            quantity=fulfillment_quantity,
            unit_cost=product.cost_price,
            condition="available",
            lot_key="",
            reason=f"Approved manager request {item.id}",
        ),
        idempotency_key=f"product-request:{item.id}",
        request_id=request_id,
        ip_address=ip_address,
        commit=False,
    )
    item.product_id = product.id
    item.product_name = product.name
    item.sku = product.sku
    item.approved_quantity = fulfillment_quantity
    item.stock_movement_id = result.movement.id
    return result


async def review_product_request(
    db: AsyncSession,
    *,
    principal: Principal,
    item: ProductRequest,
    payload: ProductRequestUpdate,
    request_id: str,
    ip_address: str | None,
    commit: bool = True,
) -> ProductRequest:
    if item.status != "requested":
        raise AppError(
            code="INVALID_PRODUCT_REQUEST_TRANSITION",
            message="Only a pending request can be approved or rejected.",
            status_code=409,
        )
    if payload.status == "approved":
        await approve_product_request_stock(
            db,
            principal=principal,
            item=item,
            selected_product_id=payload.product_id,
            approved_quantity=payload.approved_quantity,
            request_id=request_id,
            ip_address=ip_address,
        )
    item.status = payload.status
    item.admin_note = payload.admin_note.strip() if payload.admin_note else None
    item.reviewed_by = principal.user_id
    item.reviewed_at = datetime.now(UTC)
    item.version += 1
    record_audit(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action=f"inventory.product_request.{payload.status}",
        resource_type="product_request",
        resource_id=str(item.id),
        outcome="success",
        request_id=request_id,
        ip_address=ip_address,
        branch_id=item.branch_id,
        actor_assignment_id=principal.assignment_id_for(
            "inventory.adjust", item.branch_id
        ),
        permission_code="inventory.adjust",
        details={
            "product_id": str(item.product_id) if item.product_id else None,
            "requested_quantity": str(item.quantity),
            "approved_quantity": (
                str(item.approved_quantity) if item.approved_quantity is not None else None
            ),
            "stock_movement_id": (
                str(item.stock_movement_id) if item.stock_movement_id else None
            ),
        },
    )
    add_outbox_event(
        db,
        tenant_id=principal.tenant_id,
        event_type=f"inventory.product_request.{payload.status}.v1",
        aggregate_type="product_request",
        aggregate_id=item.id,
        aggregate_version=item.version,
        payload={
            "request_id": str(item.id),
            "branch_id": str(item.branch_id),
            "product_id": str(item.product_id) if item.product_id else None,
            "requested_quantity": str(item.quantity),
            "approved_quantity": (
                str(item.approved_quantity) if item.approved_quantity is not None else None
            ),
            "stock_movement_id": (
                str(item.stock_movement_id) if item.stock_movement_id else None
            ),
        },
        correlation_id=request_id,
        branch_id=item.branch_id,
    )
    if commit:
        await db.commit()
    return item
