import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.database import get_db
from stockhub.modules.identity.dependencies import Principal, require_permission
from stockhub.modules.identity.models import User
from stockhub.modules.notification.service import (
    enqueue_low_stock_processing,
    process_low_stock_alerts,
)
from stockhub.modules.organization.models import Branch
from stockhub.modules.sales.models import Sale, SaleLine
from stockhub.modules.sales.schemas import (
    ReceiptLineResponse,
    ReceiptResponse,
    SaleComplete,
    SaleCreate,
    SaleLineResponse,
    SaleResponse,
)
from stockhub.modules.sales.service import complete_sale, create_sale

router = APIRouter(prefix="/sales", tags=["Sales"])


async def _response(db: AsyncSession, sale: Sale) -> SaleResponse:
    lines = list(
        (
            await db.scalars(
                select(SaleLine).where(SaleLine.sale_id == sale.id).order_by(SaleLine.line_number)
            )
        ).all()
    )
    return SaleResponse(
        id=sale.id,
        sale_number=sale.sale_number,
        branch_id=sale.branch_id,
        status=sale.status,
        payment_status=sale.payment_status,
        payment_reference=sale.payment_reference,
        currency=sale.currency,
        subtotal=sale.subtotal,
        tax_total=sale.tax_total,
        total=sale.total,
        version=sale.version,
        lines=[
            SaleLineResponse(
                id=line.id,
                product_id=line.product_id,
                location_id=line.location_id,
                product_name=line.product_name,
                sku=line.sku,
                quantity=line.quantity,
                unit_price=line.unit_price,
                tax_amount=line.tax_amount,
                line_total=line.line_total,
            )
            for line in lines
        ],
    )


@router.post("", response_model=SaleResponse, status_code=201)
async def create(
    payload: SaleCreate,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("sales.create"))],
) -> SaleResponse:
    sale = await create_sale(
        db,
        principal=principal,
        payload=payload,
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
    )
    return await _response(db, sale)


@router.post("/{sale_id}/complete", response_model=SaleResponse)
async def complete(
    sale_id: uuid.UUID,
    payload: SaleComplete,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("sales.complete"))],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=100)],
) -> SaleResponse:
    del idempotency_key  # completion is idempotent by sale state and movement keys
    sale = await complete_sale(
        db,
        principal=principal,
        sale_id=sale_id,
        payload=payload,
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
    )
    enqueue_low_stock_processing()
    background_tasks.add_task(process_low_stock_alerts)
    return await _response(db, sale)


@router.get("/{sale_id}/receipt", response_model=ReceiptResponse)
async def receipt(
    sale_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("receipts.read"))],
) -> ReceiptResponse:
    row = (
        await db.execute(
            select(Sale, Branch, User)
            .join(Branch, Branch.id == Sale.branch_id)
            .join(User, User.id == Sale.created_by)
            .where(Sale.id == sale_id, Sale.tenant_id == principal.tenant_id)
        )
    ).one_or_none()
    if row is None:
        from stockhub.core.errors import AppError

        raise AppError(code="SALE_NOT_FOUND", message="The sale was not found.", status_code=404)
    sale, branch, employee = row
    if not principal.can_access_branch(sale.branch_id):
        from stockhub.core.errors import AppError

        raise AppError(
            code="BRANCH_ACCESS_DENIED", message="Branch access denied.", status_code=403
        )
    if (
        not principal.has_permission("performance.read", sale.branch_id)
        and sale.created_by != principal.user_id
    ):
        from stockhub.core.errors import AppError

        raise AppError(
            code="RECEIPT_ACCESS_DENIED",
            message="Employees may only view receipts for their own sales.",
            status_code=403,
        )
    if sale.status != "completed" or sale.completed_at is None:
        from stockhub.core.errors import AppError

        raise AppError(
            code="RECEIPT_NOT_READY",
            message="A receipt is available after the sale is completed.",
            status_code=409,
        )
    lines = (
        await db.scalars(
            select(SaleLine).where(SaleLine.sale_id == sale.id).order_by(SaleLine.line_number)
        )
    ).all()
    return ReceiptResponse(
        sale_id=sale.id,
        receipt_number=sale.sale_number,
        branch_id=branch.id,
        branch_name=branch.name,
        branch_code=branch.code,
        branch_address=branch.address,
        employee_name=employee.display_name,
        employee_email=employee.email,
        currency=sale.currency,
        subtotal=sale.subtotal,
        tax_total=sale.tax_total,
        total=sale.total,
        payment_status=sale.payment_status,
        payment_reference=sale.payment_reference,
        completed_at=sale.completed_at,
        verification_id=str(sale.id),
        lines=[
            ReceiptLineResponse(
                product_id=line.product_id,
                product_name=line.product_name,
                sku=line.sku,
                quantity=line.quantity,
                unit_price=line.unit_price,
                tax_rate=line.tax_rate,
                tax_amount=line.tax_amount,
                line_total=line.line_total,
            )
            for line in lines
        ],
    )
