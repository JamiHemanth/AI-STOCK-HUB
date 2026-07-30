import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.database import get_db
from stockhub.modules.billing.schemas import (
    CreditNoteResponse,
    CustomerCreate,
    CustomerResponse,
    CustomerUpdate,
    InvoiceCustomerAssign,
    InvoiceResponse,
    PaymentReconcile,
    PaymentResponse,
    RefundCreate,
)
from stockhub.modules.billing.service import (
    assign_invoice_customer,
    create_customer,
    create_refund,
    get_invoice,
    issue_invoice_for_completed_sale,
    list_customers,
    list_invoices,
    list_payments,
    reconcile_payment,
    update_customer,
)
from stockhub.modules.identity.dependencies import Principal, require_permission

router = APIRouter(prefix="/billing", tags=["Billing"])


@router.get("/customers", response_model=list[CustomerResponse])
async def customers(
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("receipts.read"))],
    branch_id: uuid.UUID | None = None,
) -> list[CustomerResponse]:
    return await list_customers(db, principal=principal, branch_id=branch_id)


@router.post("/customers", response_model=CustomerResponse, status_code=201)
async def add_customer(
    payload: CustomerCreate,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("sales.complete"))],
) -> CustomerResponse:
    return await create_customer(
        db,
        principal=principal,
        payload=payload,
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
    )


@router.patch("/customers/{customer_id}", response_model=CustomerResponse)
async def change_customer(
    customer_id: uuid.UUID,
    payload: CustomerUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("sales.complete"))],
) -> CustomerResponse:
    return await update_customer(
        db, principal=principal, customer_id=customer_id, payload=payload
    )


@router.get("/invoices", response_model=list[InvoiceResponse])
async def invoices(
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("receipts.read"))],
    branch_id: uuid.UUID | None = None,
    employee_id: uuid.UUID | None = None,
) -> list[InvoiceResponse]:
    return await list_invoices(
        db,
        principal=principal,
        branch_id=branch_id,
        employee_id=employee_id,
    )


@router.post("/invoices/from-sale/{sale_id}", response_model=InvoiceResponse)
async def issue_invoice(
    sale_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("sales.complete"))],
) -> InvoiceResponse:
    return await issue_invoice_for_completed_sale(
        db, principal=principal, sale_id=sale_id
    )


@router.get("/invoices/{invoice_id}", response_model=InvoiceResponse)
async def invoice(
    invoice_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("receipts.read"))],
) -> InvoiceResponse:
    return await get_invoice(db, principal=principal, invoice_id=invoice_id)


@router.patch("/invoices/{invoice_id}/customer", response_model=InvoiceResponse)
async def set_invoice_customer(
    invoice_id: uuid.UUID,
    payload: InvoiceCustomerAssign,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("sales.complete"))],
) -> InvoiceResponse:
    return await assign_invoice_customer(
        db,
        principal=principal,
        invoice_id=invoice_id,
        customer_id=payload.customer_id,
    )


@router.post(
    "/invoices/{invoice_id}/credit-notes",
    response_model=CreditNoteResponse,
    status_code=201,
)
async def refund_invoice(
    invoice_id: uuid.UUID,
    payload: RefundCreate,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("sales.complete"))],
) -> CreditNoteResponse:
    return await create_refund(
        db,
        principal=principal,
        invoice_id=invoice_id,
        payload=payload,
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
    )


@router.get("/payments", response_model=list[PaymentResponse])
async def payments(
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("receipts.read"))],
    branch_id: uuid.UUID | None = None,
) -> list[PaymentResponse]:
    return await list_payments(db, principal=principal, branch_id=branch_id)


@router.patch("/payments/{payment_id}", response_model=PaymentResponse)
async def reconcile(
    payment_id: uuid.UUID,
    payload: PaymentReconcile,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("sales.complete"))],
) -> PaymentResponse:
    return await reconcile_payment(
        db,
        principal=principal,
        payment_id=payment_id,
        status=payload.status,
    )
