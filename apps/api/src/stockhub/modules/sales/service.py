import uuid
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.errors import AppError
from stockhub.modules.audit.service import record_audit
from stockhub.modules.catalog.models import Product
from stockhub.modules.identity.dependencies import Principal
from stockhub.modules.inventory.models import InventoryBalance, StockMovement
from stockhub.modules.platform.service import add_outbox_event
from stockhub.modules.sales.models import Sale, SaleLine
from stockhub.modules.sales.schemas import SaleComplete, SaleCreate
from stockhub.modules.warehouse.models import Location, Warehouse

MONEY = Decimal("0.0001")


def _money(value: Decimal) -> Decimal:
    return value.quantize(MONEY, rounding=ROUND_HALF_UP)


async def create_sale(
    db: AsyncSession,
    *,
    principal: Principal,
    payload: SaleCreate,
    request_id: str,
    ip_address: str | None,
) -> Sale:
    if not principal.can_access_branch(payload.branch_id):
        raise AppError(
            code="BRANCH_ACCESS_DENIED", message="Branch access denied.", status_code=403
        )
    if len({(line.product_id, line.location_id) for line in payload.lines}) != len(payload.lines):
        raise AppError(
            code="DUPLICATE_SALE_LINE",
            message="Each product/location pair may appear once.",
            status_code=422,
        )

    products: dict[uuid.UUID, Product] = {}
    subtotal = Decimal("0")
    tax_total = Decimal("0")
    line_values: list[tuple[SaleCreate, Product, Decimal, Decimal, Decimal]] = []
    for line in payload.lines:
        product = await db.scalar(
            select(Product).where(
                Product.id == line.product_id,
                Product.tenant_id == principal.tenant_id,
                Product.is_active.is_(True),
                Product.deleted_at.is_(None),
            )
        )
        if product is None:
            raise AppError(
                code="PRODUCT_NOT_FOUND", message="A sale product was not found.", status_code=404
            )
        location_branch = await db.scalar(
            select(Warehouse.branch_id)
            .join(Location, Location.warehouse_id == Warehouse.id)
            .where(
                Location.id == line.location_id,
                Location.tenant_id == principal.tenant_id,
                Location.is_active.is_(True),
                Warehouse.branch_id == payload.branch_id,
                Warehouse.tenant_id == principal.tenant_id,
                Warehouse.is_active.is_(True),
            )
        )
        if location_branch != payload.branch_id:
            raise AppError(
                code="LOCATION_BRANCH_MISMATCH",
                message="A sale location is outside the branch.",
                status_code=409,
            )
        line_subtotal = _money(product.selling_price * line.quantity)
        line_tax = _money(line_subtotal * product.tax_rate / Decimal("100"))
        products[line.product_id] = product
        subtotal += line_subtotal
        tax_total += line_tax
        line_values.append((payload, product, line.quantity, line_subtotal, line_tax))

    sale = Sale(
        tenant_id=principal.tenant_id,
        branch_id=payload.branch_id,
        created_by=principal.user_id,
        sale_number=f"{datetime.now(UTC):%Y%m%d%H%M%S}-{uuid.uuid4().hex[:8].upper()}",
        currency="INR",
        subtotal=_money(subtotal),
        tax_total=_money(tax_total),
        total=_money(subtotal + tax_total),
    )
    db.add(sale)
    await db.flush()
    for number, (_payload, product, quantity, line_subtotal, line_tax) in enumerate(
        line_values, start=1
    ):
        db.add(
            SaleLine(
                tenant_id=principal.tenant_id,
                sale_id=sale.id,
                product_id=product.id,
                location_id=payload.lines[number - 1].location_id,
                line_number=number,
                product_name=product.name,
                sku=product.sku,
                quantity=quantity,
                unit_price=product.selling_price,
                tax_rate=product.tax_rate,
                tax_amount=line_tax,
                line_total=_money(line_subtotal + line_tax),
            )
        )
    record_audit(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="sales.create",
        resource_type="sale",
        resource_id=str(sale.id),
        outcome="success",
        request_id=request_id,
        ip_address=ip_address,
        branch_id=payload.branch_id,
        actor_assignment_id=principal.assignment_id_for("sales.create", payload.branch_id),
        permission_code="sales.create",
        correlation_id=request_id,
        details={"sale_number": sale.sale_number, "total": str(sale.total)},
    )
    await db.commit()
    await db.refresh(sale)
    return sale


async def complete_sale(
    db: AsyncSession,
    *,
    principal: Principal,
    sale_id: uuid.UUID,
    payload: SaleComplete,
    request_id: str,
    ip_address: str | None,
) -> Sale:
    sale = await db.scalar(
        select(Sale)
        .where(Sale.id == sale_id, Sale.tenant_id == principal.tenant_id)
        .with_for_update()
    )
    if sale is None:
        raise AppError(code="SALE_NOT_FOUND", message="The sale was not found.", status_code=404)
    if not principal.can_access_branch(sale.branch_id):
        raise AppError(
            code="BRANCH_ACCESS_DENIED", message="Branch access denied.", status_code=403
        )
    if sale.status == "completed":
        return sale
    if sale.status != "draft":
        raise AppError(
            code="SALE_INVALID_STATE", message="Only draft sales can be completed.", status_code=409
        )

    lines = list(
        (
            await db.scalars(
                select(SaleLine).where(SaleLine.sale_id == sale.id).order_by(SaleLine.line_number)
            )
        ).all()
    )
    if not lines:
        raise AppError(
            code="SALE_EMPTY", message="A sale must contain at least one line.", status_code=409
        )
    for line in lines:
        balance = await db.scalar(
            select(InventoryBalance)
            .where(
                InventoryBalance.tenant_id == principal.tenant_id,
                InventoryBalance.branch_id == sale.branch_id,
                InventoryBalance.location_id == line.location_id,
                InventoryBalance.product_id == line.product_id,
                InventoryBalance.lot_key == "",
                InventoryBalance.condition == "available",
            )
            .with_for_update()
        )
        if balance is None or balance.available < line.quantity:
            available = balance.available if balance is not None else Decimal("0")
            raise AppError(
                code="INSUFFICIENT_STOCK",
                message=f"Insufficient stock for {line.sku}.",
                status_code=409,
                details=[
                    {"sku": line.sku, "available": str(available), "requested": str(line.quantity)}
                ],
            )
        balance.on_hand -= line.quantity
        balance.version += 1
        line.unit_cost_snapshot = balance.average_cost
        movement = StockMovement(
            tenant_id=principal.tenant_id,
            branch_id=sale.branch_id,
            product_id=line.product_id,
            source_location_id=line.location_id,
            destination_location_id=None,
            movement_type="sale",
            quantity=line.quantity,
            unit_cost=balance.average_cost,
            lot_key="",
            source_condition="available",
            destination_condition=None,
            reason=f"Sale {sale.sale_number}",
            source_document_type="sale",
            source_document_id=sale.id,
            actor_id=principal.user_id,
            idempotency_key=f"sale:{sale.id}:line:{line.id}",
            correlation_id=request_id,
            occurred_at=datetime.now(UTC),
        )
        db.add(movement)

    sale.status = "completed"
    sale.payment_status = "paid"
    sale.payment_reference = payload.payment_reference
    sale.completed_at = datetime.now(UTC)
    sale.version += 1
    record_audit(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="sales.complete",
        resource_type="sale",
        resource_id=str(sale.id),
        outcome="success",
        request_id=request_id,
        ip_address=ip_address,
        branch_id=sale.branch_id,
        actor_assignment_id=principal.assignment_id_for("sales.complete", sale.branch_id),
        permission_code="sales.complete",
        correlation_id=request_id,
        details={"sale_number": sale.sale_number, "payment_reference": payload.payment_reference},
    )
    add_outbox_event(
        db,
        tenant_id=principal.tenant_id,
        event_type="sales.completed.v1",
        aggregate_type="sale",
        aggregate_id=sale.id,
        aggregate_version=sale.version,
        payload={
            "sale_id": str(sale.id),
            "branch_id": str(sale.branch_id),
            "total": str(sale.total),
        },
        correlation_id=request_id,
        branch_id=sale.branch_id,
    )
    from stockhub.modules.billing.service import ensure_invoice_for_sale

    await ensure_invoice_for_sale(db, principal=principal, sale=sale)
    await db.commit()
    await db.refresh(sale)
    return sale
