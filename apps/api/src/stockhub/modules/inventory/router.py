import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Query, Request
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.database import get_db
from stockhub.core.errors import AppError
from stockhub.modules.audit.service import record_audit
from stockhub.modules.catalog.models import Product
from stockhub.modules.identity.dependencies import Principal, require_permission
from stockhub.modules.identity.models import User
from stockhub.modules.inventory.models import InventoryBalance, ProductRequest
from stockhub.modules.inventory.schemas import (
    AdjustmentResponse,
    InventoryAdjustment,
    InventoryBalanceResponse,
    InventoryPage,
    InventorySummaryResponse,
    ProductRequestCreate,
    ProductRequestResponse,
    ProductRequestUpdate,
)
from stockhub.modules.inventory.service import adjust_inventory, review_product_request
from stockhub.modules.notification.service import (
    deliver_pending_approval_emails,
    enqueue_approval_email_delivery,
    enqueue_low_stock_processing,
    process_low_stock_alerts,
    queue_product_request_approval_email,
)
from stockhub.modules.organization.models import Branch
from stockhub.modules.platform.service import add_outbox_event

router = APIRouter(prefix="/inventory", tags=["Inventory"])


def _balance_response(
    balance: InventoryBalance,
    *,
    show_cost: bool,
) -> InventoryBalanceResponse:
    return InventoryBalanceResponse(
        id=balance.id,
        branch_id=balance.branch_id,
        location_id=balance.location_id,
        product_id=balance.product_id,
        lot_key=balance.lot_key,
        condition=balance.condition,
        on_hand=balance.on_hand,
        reserved=balance.reserved,
        available=balance.available,
        average_cost=balance.average_cost if show_cost else None,
        version=balance.version,
    )


@router.get("", response_model=InventoryPage)
async def list_inventory(
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("inventory.read"))],
    branch_id: uuid.UUID,
    product_id: uuid.UUID | None = None,
    cursor: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> InventoryPage:
    if not principal.can_access_branch(branch_id):
        raise AppError(
            code="BRANCH_ACCESS_DENIED", message="Branch access denied.", status_code=403
        )
    statement = select(InventoryBalance).where(
        InventoryBalance.tenant_id == principal.tenant_id,
        InventoryBalance.branch_id == branch_id,
    )
    if product_id:
        statement = statement.where(InventoryBalance.product_id == product_id)
    if cursor:
        statement = statement.where(InventoryBalance.id > cursor)
    balances = list(
        (await db.scalars(statement.order_by(InventoryBalance.id).limit(limit + 1))).all()
    )
    next_cursor = balances[limit - 1].id if len(balances) > limit else None
    return InventoryPage(
        items=[
            _balance_response(
                item,
                show_cost="branches.all" in principal.permissions,
            )
            for item in balances[:limit]
        ],
        next_cursor=next_cursor,
    )


@router.get("/summary", response_model=InventorySummaryResponse)
async def inventory_summary(
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("inventory.read"))],
    branch_id: uuid.UUID,
) -> InventorySummaryResponse:
    if not principal.can_access_branch(branch_id):
        raise AppError(
            code="BRANCH_ACCESS_DENIED", message="Branch access denied.", status_code=403
        )
    row = (
        await db.execute(
            select(
                func.coalesce(func.sum(InventoryBalance.on_hand), 0),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                InventoryBalance.condition == "available",
                                InventoryBalance.on_hand - InventoryBalance.reserved,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(InventoryBalance.on_hand * InventoryBalance.average_cost),
                    0,
                ),
                func.count(func.distinct(InventoryBalance.product_id)),
                func.coalesce(
                    func.sum(
                        case(
                            (
                                (InventoryBalance.condition == "available")
                                & (
                                    InventoryBalance.on_hand - InventoryBalance.reserved
                                    <= 10
                                ),
                                1,
                            ),
                            else_=0,
                        )
                    ),
                    0,
                ),
            ).where(
                InventoryBalance.tenant_id == principal.tenant_id,
                InventoryBalance.branch_id == branch_id,
            )
        )
    ).one()
    return InventorySummaryResponse(
        branch_id=branch_id,
        total_units=Decimal(row[0]),
        available_units=Decimal(row[1]),
        inventory_value=(
            Decimal(row[2]) if "branches.all" in principal.permissions else None
        ),
        stocked_products=int(row[3]),
        low_stock_lines=int(row[4]),
    )


@router.post("/adjustments", response_model=AdjustmentResponse, status_code=201)
async def create_adjustment(
    payload: InventoryAdjustment,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("inventory.adjust"))],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=100)],
) -> AdjustmentResponse:
    if "branches.all" not in principal.permissions:
        raise AppError(
            code="ADMIN_REQUIRED",
            message="Only administrators can make manual stock adjustments.",
            status_code=403,
        )
    if payload.direction == "in":
        raise AppError(
            code="PRODUCT_REQUEST_APPROVAL_REQUIRED",
            message=(
                "Inbound stock can only be added by approving a manager product request."
            ),
            status_code=409,
        )
    result = await adjust_inventory(
        db,
        principal=principal,
        payload=payload,
        idempotency_key=idempotency_key,
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
    )
    enqueue_low_stock_processing()
    background_tasks.add_task(process_low_stock_alerts)
    return AdjustmentResponse(
        movement_id=result.movement.id,
        balance=_balance_response(
            result.balance,
            show_cost="branches.all" in principal.permissions,
        ),
        replayed=result.replayed,
    )


def _request_response(row: tuple[ProductRequest, str, str, str]) -> ProductRequestResponse:
    request_item, branch_code, branch_name, requester_name = row
    return ProductRequestResponse(
        id=request_item.id,
        branch_id=request_item.branch_id,
        branch_code=branch_code,
        branch_name=branch_name,
        requested_by=request_item.requested_by,
        requester_name=requester_name,
        product_id=request_item.product_id,
        product_name=request_item.product_name,
        sku=request_item.sku,
        quantity=request_item.quantity,
        approved_quantity=request_item.approved_quantity,
        priority=request_item.priority,
        reason=request_item.reason,
        status=request_item.status,
        admin_note=request_item.admin_note,
        reviewed_by=request_item.reviewed_by,
        reviewed_at=request_item.reviewed_at,
        stock_movement_id=request_item.stock_movement_id,
        created_at=request_item.created_at,
        updated_at=request_item.updated_at,
    )


def _request_statement(tenant_id: uuid.UUID):  # type: ignore[no-untyped-def]
    return (
        select(ProductRequest, Branch.code, Branch.name, User.display_name)
        .join(Branch, Branch.id == ProductRequest.branch_id)
        .join(User, User.id == ProductRequest.requested_by)
        .where(ProductRequest.tenant_id == tenant_id)
    )


@router.get("/product-requests", response_model=list[ProductRequestResponse])
async def product_requests(
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("inventory.read"))],
    branch_id: uuid.UUID | None = None,
) -> list[ProductRequestResponse]:
    statement = _request_statement(principal.tenant_id)
    if branch_id is not None:
        if not principal.can_access_branch(branch_id):
            raise AppError(
                code="BRANCH_ACCESS_DENIED",
                message="Branch access denied.",
                status_code=403,
            )
        statement = statement.where(ProductRequest.branch_id == branch_id)
    elif "branches.all" not in principal.permissions:
        statement = statement.where(ProductRequest.branch_id.in_(principal.branch_ids))
    rows = (
        await db.execute(statement.order_by(ProductRequest.created_at.desc()))
    ).all()
    return [_request_response(row) for row in rows]


@router.post(
    "/product-requests",
    response_model=ProductRequestResponse,
    status_code=201,
)
async def create_product_request(
    payload: ProductRequestCreate,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("inventory.read"))],
) -> ProductRequestResponse:
    if "performance.read" not in principal.permissions or "branches.all" in principal.permissions:
        raise AppError(
            code="MANAGER_REQUIRED",
            message="Only branch managers can submit product requirements.",
            status_code=403,
        )
    if not principal.can_access_branch(payload.branch_id):
        raise AppError(
            code="BRANCH_ACCESS_DENIED",
            message="Branch access denied.",
            status_code=403,
        )
    branch = await db.scalar(
        select(Branch).where(
            Branch.id == payload.branch_id,
            Branch.tenant_id == principal.tenant_id,
            Branch.status == "active",
            Branch.deleted_at.is_(None),
        )
    )
    if branch is None:
        raise AppError(
            code="BRANCH_NOT_FOUND",
            message="The branch was not found.",
            status_code=404,
        )
    product = None
    if payload.product_id is not None:
        product = await db.scalar(
            select(Product).where(
                Product.id == payload.product_id,
                Product.tenant_id == principal.tenant_id,
                Product.deleted_at.is_(None),
            )
        )
        if product is None:
            raise AppError(
                code="PRODUCT_NOT_FOUND",
                message="The selected product was not found.",
                status_code=404,
            )
    duplicate_statement = select(ProductRequest.id).where(
        ProductRequest.tenant_id == principal.tenant_id,
        ProductRequest.branch_id == payload.branch_id,
        ProductRequest.status == "requested",
    )
    if product is not None:
        duplicate_statement = duplicate_statement.where(
            ProductRequest.product_id == product.id
        )
    else:
        duplicate_statement = duplicate_statement.where(
            ProductRequest.product_id.is_(None),
            func.lower(ProductRequest.product_name)
            == payload.product_name.strip().casefold(),
        )
    if await db.scalar(duplicate_statement) is not None:
        raise AppError(
            code="DUPLICATE_PRODUCT_REQUEST",
            message="An open request for this product already exists in the branch.",
            status_code=409,
        )
    item = ProductRequest(
        tenant_id=principal.tenant_id,
        branch_id=payload.branch_id,
        requested_by=principal.user_id,
        product_id=payload.product_id,
        product_name=product.name if product is not None else payload.product_name.strip(),
        sku=product.sku if product is not None else (
            payload.sku.strip().upper() if payload.sku else None
        ),
        quantity=payload.quantity,
        priority=payload.priority,
        reason=payload.reason.strip(),
        status="requested",
    )
    db.add(item)
    await db.flush()
    record_audit(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="inventory.product_request.create",
        resource_type="product_request",
        resource_id=str(item.id),
        outcome="success",
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
        branch_id=item.branch_id,
        details={
            "product_id": str(item.product_id) if item.product_id else None,
            "quantity": str(item.quantity),
            "priority": item.priority,
        },
    )
    add_outbox_event(
        db,
        tenant_id=principal.tenant_id,
        event_type="inventory.product.requested.v1",
        aggregate_type="product_request",
        aggregate_id=item.id,
        aggregate_version=item.version,
        payload={
            "request_id": str(item.id),
            "branch_id": str(item.branch_id),
            "product_id": str(item.product_id) if item.product_id else None,
            "quantity": str(item.quantity),
        },
        correlation_id=request.state.request_id,
        branch_id=item.branch_id,
    )
    queue_product_request_approval_email(db, item=item)
    await db.commit()
    enqueue_approval_email_delivery()
    background_tasks.add_task(deliver_pending_approval_emails)
    row = (
        await db.execute(
            _request_statement(principal.tenant_id).where(ProductRequest.id == item.id)
        )
    ).one()
    return _request_response(row)


@router.patch(
    "/product-requests/{request_id}",
    response_model=ProductRequestResponse,
)
async def update_product_request(
    request_id: uuid.UUID,
    payload: ProductRequestUpdate,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("inventory.adjust"))],
) -> ProductRequestResponse:
    if "branches.all" not in principal.permissions:
        raise AppError(
            code="ADMIN_REQUIRED",
            message="Only administrators can review product requests.",
            status_code=403,
        )
    item = await db.scalar(
        select(ProductRequest)
        .where(
            ProductRequest.id == request_id,
            ProductRequest.tenant_id == principal.tenant_id,
        )
        .with_for_update()
    )
    if item is None:
        raise AppError(
            code="PRODUCT_REQUEST_NOT_FOUND",
            message="The product request was not found.",
            status_code=404,
        )
    if item.status != "requested":
        if item.status == payload.status:
            row = (
                await db.execute(
                    _request_statement(principal.tenant_id).where(
                        ProductRequest.id == item.id
                    )
                )
            ).one()
            return _request_response(row)
        raise AppError(
            code="INVALID_PRODUCT_REQUEST_TRANSITION",
            message="Only a pending request can be approved or rejected.",
            status_code=409,
        )
    await review_product_request(
        db,
        principal=principal,
        item=item,
        payload=payload,
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
    )
    row = (
        await db.execute(
            _request_statement(principal.tenant_id).where(ProductRequest.id == item.id)
        )
    ).one()
    return _request_response(row)
