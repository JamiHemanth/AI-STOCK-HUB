import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import String, cast, exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.database import get_db
from stockhub.core.errors import AppError
from stockhub.modules.audit.service import record_audit
from stockhub.modules.catalog.models import (
    BranchProductPolicy,
    Category,
    Product,
    ProductIdentifier,
)
from stockhub.modules.catalog.schemas import (
    ProductBranchResponse,
    ProductCreate,
    ProductPage,
    ProductPricingUpdate,
    ProductResponse,
)
from stockhub.modules.identity.dependencies import (
    Principal,
    get_current_principal,
    require_permission,
)
from stockhub.modules.inventory.schemas import InventoryAdjustment
from stockhub.modules.inventory.service import adjust_inventory
from stockhub.modules.organization.models import Branch
from stockhub.modules.platform.service import add_outbox_event
from stockhub.modules.warehouse.models import Location, Warehouse

router = APIRouter(prefix="/products", tags=["Products"])


def _response(
    product: Product,
    branches: list[ProductBranchResponse] | None = None,
    *,
    show_financials: bool = False,
) -> ProductResponse:
    product_branches = branches or []
    return ProductResponse(
        id=product.id,
        sku=product.sku,
        name=product.name,
        description=product.description,
        category_id=product.category_id,
        unit=product.unit,
        selling_price=product.selling_price,
        cost_price=product.cost_price if show_financials else None,
        margin_percent=product.margin_percent if show_financials else None,
        unit_profit=(
            product.selling_price - product.cost_price if show_financials else None
        ),
        tax_rate=product.tax_rate,
        track_lots=product.track_lots,
        track_expiry=product.track_expiry,
        is_active=product.is_active,
        version=product.version,
        available_all_branches=not product_branches,
        branches=product_branches,
    )


async def _responses(
    db: AsyncSession,
    products: list[Product],
    tenant_id: uuid.UUID,
    *,
    show_financials: bool,
) -> list[ProductResponse]:
    if not products:
        return []
    rows = (
        await db.execute(
            select(
                BranchProductPolicy.product_id,
                Branch.id,
                Branch.code,
                Branch.name,
            )
            .join(Branch, Branch.id == BranchProductPolicy.branch_id)
            .where(
                BranchProductPolicy.tenant_id == tenant_id,
                BranchProductPolicy.product_id.in_([product.id for product in products]),
                BranchProductPolicy.is_available.is_(True),
                Branch.tenant_id == tenant_id,
                Branch.deleted_at.is_(None),
            )
            .order_by(Branch.name)
        )
    ).all()
    grouped: dict[uuid.UUID, list[ProductBranchResponse]] = {}
    for product_id, branch_id, code, name in rows:
        grouped.setdefault(product_id, []).append(
            ProductBranchResponse(id=branch_id, code=code, name=name)
        )
    return [
        _response(
            product,
            grouped.get(product.id),
            show_financials=show_financials,
        )
        for product in products
    ]


@router.get("", response_model=ProductPage)
async def list_products(
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(get_current_principal)],
    query: Annotated[str | None, Query(max_length=100)] = None,
    cursor: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    branch_id: uuid.UUID | None = None,
) -> ProductPage:
    statement = select(Product).where(
        Product.tenant_id == principal.tenant_id, Product.deleted_at.is_(None)
    )
    if query:
        pattern = f"%{query}%"
        statement = statement.where(
            or_(
                Product.sku.ilike(pattern),
                Product.name.ilike(pattern),
                cast(Product.id, String).ilike(pattern),
            )
        )
    if branch_id is not None:
        if not principal.can_access_branch(branch_id):
            raise AppError(
                code="BRANCH_ACCESS_DENIED",
                message="You do not have access to the selected branch.",
                status_code=403,
            )
        any_policy = exists(
            select(BranchProductPolicy.id).where(
                BranchProductPolicy.tenant_id == principal.tenant_id,
                BranchProductPolicy.product_id == Product.id,
            )
        )
        selected_policy = exists(
            select(BranchProductPolicy.id).where(
                BranchProductPolicy.tenant_id == principal.tenant_id,
                BranchProductPolicy.product_id == Product.id,
                BranchProductPolicy.branch_id == branch_id,
                BranchProductPolicy.is_available.is_(True),
            )
        )
        statement = statement.where(or_(~any_policy, selected_policy))
    if cursor:
        statement = statement.where(Product.id > cursor)
    products = list((await db.scalars(statement.order_by(Product.id).limit(limit + 1))).all())
    next_cursor = products[limit - 1].id if len(products) > limit else None
    page_products = products[:limit]
    return ProductPage(
        items=await _responses(
            db,
            page_products,
            principal.tenant_id,
            show_financials="branches.all" in principal.permissions,
        ),
        next_cursor=next_cursor,
    )


@router.post("", response_model=ProductResponse, status_code=201)
async def create_product(
    payload: ProductCreate,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("catalog.write"))],
) -> ProductResponse:
    if "branches.all" not in principal.permissions:
        raise AppError(
            code="ADMIN_REQUIRED",
            message="Only administrators can create products and set margins.",
            status_code=403,
        )
    normalized_sku = payload.sku.upper()
    duplicate = await db.scalar(
        select(Product.id).where(
            Product.tenant_id == principal.tenant_id,
            Product.sku == normalized_sku,
            Product.deleted_at.is_(None),
        )
    )
    if duplicate is not None:
        raise AppError(
            code="DUPLICATE_SKU",
            message=f"SKU {normalized_sku} already exists. Use a different SKU.",
            status_code=409,
        )
    normalized_identifiers = list(
        dict.fromkeys(item.strip() for item in payload.identifiers if item.strip())
    )
    if normalized_identifiers:
        duplicate_identifier = await db.scalar(
            select(ProductIdentifier.value).where(
                ProductIdentifier.tenant_id == principal.tenant_id,
                ProductIdentifier.value.in_(normalized_identifiers),
            )
        )
        if duplicate_identifier is not None:
            raise AppError(
                code="DUPLICATE_PRODUCT_IDENTIFIER",
                message=f"Barcode {duplicate_identifier} is already assigned to another product.",
                status_code=409,
            )
    requested_branches = list(dict.fromkeys(payload.branch_ids))
    if not payload.all_branches and not requested_branches:
        raise AppError(
            code="PRODUCT_BRANCH_REQUIRED",
            message="Select at least one branch or choose All branches.",
            status_code=422,
        )
    branch_rows: list[Branch] = []
    if not payload.all_branches:
        if any(not principal.can_access_branch(branch_id) for branch_id in requested_branches):
            raise AppError(
                code="BRANCH_ACCESS_DENIED",
                message="You do not have access to one or more selected branches.",
                status_code=403,
            )
        branch_rows = list(
            (
                await db.scalars(
                    select(Branch).where(
                        Branch.tenant_id == principal.tenant_id,
                        Branch.id.in_(requested_branches),
                        Branch.status == "active",
                        Branch.deleted_at.is_(None),
                    )
                )
            ).all()
        )
        if len(branch_rows) != len(requested_branches):
            raise AppError(
                code="BRANCH_NOT_FOUND",
                message="One or more selected branches were not found.",
                status_code=404,
            )
    opening_branch: Branch | None = None
    if payload.initial_quantity > 0:
        if payload.initial_branch_id is None:
            raise AppError(
                code="INITIAL_STOCK_BRANCH_REQUIRED",
                message="Select one branch for the opening product quantity.",
                status_code=422,
            )
        if not payload.all_branches and payload.initial_branch_id not in requested_branches:
            raise AppError(
                code="INITIAL_STOCK_BRANCH_MISMATCH",
                message="Opening stock must belong to an available product branch.",
                status_code=422,
            )
        opening_branch = next(
            (branch for branch in branch_rows if branch.id == payload.initial_branch_id),
            None,
        )
        if opening_branch is None:
            opening_branch = await db.scalar(
                select(Branch).where(
                    Branch.id == payload.initial_branch_id,
                    Branch.tenant_id == principal.tenant_id,
                    Branch.status == "active",
                    Branch.deleted_at.is_(None),
                )
            )
        if opening_branch is None:
            raise AppError(
                code="BRANCH_NOT_FOUND",
                message="The opening-stock branch was not found.",
                status_code=404,
            )
    if payload.category_id:
        category = await db.scalar(
            select(Category.id).where(
                Category.id == payload.category_id,
                Category.tenant_id == principal.tenant_id,
                Category.deleted_at.is_(None),
            )
        )
        if category is None:
            raise AppError(
                code="CATEGORY_NOT_FOUND", message="The category was not found.", status_code=404
            )
    if payload.cost_price is None and payload.selling_price is None:
        raise AppError(
            code="PRODUCT_PRICE_REQUIRED",
            message="Enter the product cost and margin.",
            status_code=422,
        )
    cost_price = payload.cost_price if payload.cost_price is not None else payload.selling_price
    assert cost_price is not None
    selling_price = (
        (
            cost_price
            * (Decimal("1") + payload.margin_percent / Decimal("100"))
        ).quantize(Decimal("0.0001"))
        if payload.cost_price is not None
        else payload.selling_price
    )
    assert selling_price is not None
    product = Product(
        tenant_id=principal.tenant_id,
        sku=normalized_sku,
        name=payload.name.strip(),
        description=payload.description,
        category_id=payload.category_id,
        unit=payload.unit,
        selling_price=selling_price,
        cost_price=cost_price,
        margin_percent=payload.margin_percent if payload.cost_price is not None else Decimal("0"),
        tax_rate=payload.tax_rate,
        track_lots=payload.track_lots,
        track_expiry=payload.track_expiry,
    )
    db.add(product)
    await db.flush()
    for branch in branch_rows:
        db.add(
            BranchProductPolicy(
                tenant_id=principal.tenant_id,
                branch_id=branch.id,
                product_id=product.id,
                is_available=True,
                updated_by=principal.user_id,
            )
        )
    for value in normalized_identifiers:
        db.add(
            ProductIdentifier(
                tenant_id=principal.tenant_id,
                product_id=product.id,
                kind="barcode",
                value=value,
            )
        )
    if opening_branch is not None:
        location_id = await db.scalar(
            select(Location.id)
            .join(Warehouse, Warehouse.id == Location.warehouse_id)
            .where(
                Location.tenant_id == principal.tenant_id,
                Location.is_active.is_(True),
                Location.deleted_at.is_(None),
                Warehouse.tenant_id == principal.tenant_id,
                Warehouse.branch_id == opening_branch.id,
                Warehouse.is_active.is_(True),
                Warehouse.deleted_at.is_(None),
            )
            .order_by(Warehouse.is_default.desc(), Location.created_at, Location.id)
        )
        if location_id is None:
            raise AppError(
                code="BRANCH_LOCATION_NOT_FOUND",
                message="The selected branch has no active inventory location.",
                status_code=409,
            )
        await adjust_inventory(
            db,
            principal=principal,
            payload=InventoryAdjustment(
                branch_id=opening_branch.id,
                location_id=location_id,
                product_id=product.id,
                direction="in",
                quantity=payload.initial_quantity,
                unit_cost=product.cost_price,
                condition="available",
                lot_key="",
                reason=f"Opening stock for product {product.sku}",
            ),
            idempotency_key=f"product-opening:{product.id}:{opening_branch.id}",
            request_id=request.state.request_id,
            ip_address=request.client.host if request.client else None,
            commit=False,
        )
    record_audit(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="catalog.product.create",
        resource_type="product",
        resource_id=str(product.id),
        outcome="success",
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
        details={"sku": product.sku},
    )
    add_outbox_event(
        db,
        tenant_id=principal.tenant_id,
        event_type="catalog.product.created.v1",
        aggregate_type="product",
        aggregate_id=product.id,
        aggregate_version=product.version,
        payload={"product_id": str(product.id), "sku": product.sku},
        correlation_id=request.state.request_id,
    )
    await db.commit()
    return _response(
        product,
        [
            ProductBranchResponse(id=branch.id, code=branch.code, name=branch.name)
            for branch in sorted(branch_rows, key=lambda item: item.name)
        ],
        show_financials=True,
    )


@router.patch("/{product_id}/pricing", response_model=ProductResponse)
async def update_product_pricing(
    product_id: uuid.UUID,
    payload: ProductPricingUpdate,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("catalog.write"))],
) -> ProductResponse:
    if "branches.all" not in principal.permissions:
        raise AppError(
            code="ADMIN_REQUIRED",
            message="Only administrators can update product margins.",
            status_code=403,
        )
    product = await db.scalar(
        select(Product)
        .where(
            Product.id == product_id,
            Product.tenant_id == principal.tenant_id,
            Product.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if product is None:
        raise AppError(
            code="PRODUCT_NOT_FOUND",
            message="The product was not found.",
            status_code=404,
        )
    product.cost_price = payload.cost_price
    product.margin_percent = payload.margin_percent
    product.selling_price = (
        payload.cost_price
        * (Decimal("1") + payload.margin_percent / Decimal("100"))
    ).quantize(Decimal("0.0001"))
    product.version += 1
    record_audit(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="catalog.product.pricing.update",
        resource_type="product",
        resource_id=str(product.id),
        outcome="success",
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
        details={
            "sku": product.sku,
            "margin_percent": str(product.margin_percent),
        },
    )
    add_outbox_event(
        db,
        tenant_id=principal.tenant_id,
        event_type="catalog.product.pricing.updated.v1",
        aggregate_type="product",
        aggregate_id=product.id,
        aggregate_version=product.version,
        payload={
            "product_id": str(product.id),
            "selling_price": str(product.selling_price),
        },
        correlation_id=request.state.request_id,
    )
    await db.commit()
    responses = await _responses(
        db,
        [product],
        principal.tenant_id,
        show_financials=True,
    )
    return responses[0]
