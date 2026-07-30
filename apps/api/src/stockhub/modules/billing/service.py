import uuid
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.errors import AppError
from stockhub.modules.audit.service import record_audit
from stockhub.modules.billing.models import (
    CreditNote,
    CreditNoteLine,
    Customer,
    DocumentSequence,
    Invoice,
    PaymentRecord,
)
from stockhub.modules.billing.schemas import (
    CreditNoteLineResponse,
    CreditNoteResponse,
    CustomerCreate,
    CustomerResponse,
    CustomerUpdate,
    InvoiceLineResponse,
    InvoiceResponse,
    PaymentResponse,
    RefundCreate,
)
from stockhub.modules.identity.dependencies import Principal
from stockhub.modules.identity.models import User
from stockhub.modules.inventory.models import InventoryBalance, StockMovement
from stockhub.modules.organization.models import Branch
from stockhub.modules.platform.service import add_outbox_event
from stockhub.modules.sales.models import Sale, SaleLine

MONEY = Decimal("0.0001")
ZERO = Decimal("0")


def _money(value: Decimal) -> Decimal:
    return value.quantize(MONEY, rounding=ROUND_HALF_UP)


def _fiscal_year(at: datetime) -> str:
    first = at.year if at.month >= 4 else at.year - 1
    return f"{first}-{str(first + 1)[-2:]}"


def _ensure_branch(principal: Principal, branch_id: uuid.UUID) -> None:
    if not principal.can_access_branch(branch_id):
        raise AppError(
            code="BRANCH_ACCESS_DENIED", message="Branch access denied.", status_code=403
        )


async def _next_document_number(
    db: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    branch: Branch,
    document_type: str,
    issued_at: datetime,
) -> tuple[str, str]:
    fiscal_year = _fiscal_year(issued_at)
    sequence = await db.scalar(
        select(DocumentSequence)
        .where(
            DocumentSequence.tenant_id == tenant_id,
            DocumentSequence.branch_id == branch.id,
            DocumentSequence.document_type == document_type,
            DocumentSequence.fiscal_year == fiscal_year,
        )
        .with_for_update()
    )
    if sequence is None:
        number = 1
        sequence = DocumentSequence(
            tenant_id=tenant_id,
            branch_id=branch.id,
            document_type=document_type,
            fiscal_year=fiscal_year,
            next_number=2,
        )
        db.add(sequence)
    else:
        number = sequence.next_number
        sequence.next_number += 1
    prefix = "INV" if document_type == "invoice" else "CN"
    return f"{prefix}-{branch.code}-{fiscal_year}-{number:06d}", fiscal_year


def _customer_response(customer: Customer) -> CustomerResponse:
    return CustomerResponse(
        id=customer.id,
        branch_id=customer.branch_id,
        customer_number=customer.customer_number,
        name=customer.name,
        email=customer.email,
        phone=customer.phone,
        gstin=customer.gstin,
        address=customer.address,
        status=customer.status,
    )


async def create_customer(
    db: AsyncSession,
    *,
    principal: Principal,
    payload: CustomerCreate,
    request_id: str,
    ip_address: str | None,
) -> CustomerResponse:
    _ensure_branch(principal, payload.branch_id)
    branch_exists = await db.scalar(
        select(Branch.id).where(
            Branch.id == payload.branch_id,
            Branch.tenant_id == principal.tenant_id,
            Branch.status == "active",
            Branch.deleted_at.is_(None),
        )
    )
    if branch_exists is None:
        raise AppError(code="BRANCH_NOT_FOUND", message="Branch not found.", status_code=404)
    customer = Customer(
        tenant_id=principal.tenant_id,
        branch_id=payload.branch_id,
        customer_number=f"CUS-{datetime.now(UTC):%Y%m%d}-{uuid.uuid4().hex[:8].upper()}",
        name=payload.name.strip(),
        email=str(payload.email).lower() if payload.email else None,
        phone=payload.phone,
        gstin=payload.gstin.upper() if payload.gstin else None,
        address=payload.address,
        status="active",
        created_by=principal.user_id,
    )
    db.add(customer)
    await db.flush()
    record_audit(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="billing.customer.create",
        resource_type="customer",
        resource_id=str(customer.id),
        outcome="success",
        request_id=request_id,
        ip_address=ip_address,
        branch_id=customer.branch_id,
        actor_assignment_id=principal.assignment_id_for("sales.complete", customer.branch_id),
        permission_code="sales.complete",
        correlation_id=request_id,
        details={"branch_id": str(customer.branch_id), "customer_number": customer.customer_number},
    )
    await db.commit()
    return _customer_response(customer)


async def list_customers(
    db: AsyncSession, *, principal: Principal, branch_id: uuid.UUID | None
) -> list[CustomerResponse]:
    if branch_id is not None:
        _ensure_branch(principal, branch_id)
    statement = select(Customer).where(Customer.tenant_id == principal.tenant_id)
    if branch_id is not None:
        statement = statement.where(Customer.branch_id == branch_id)
    elif not principal.scope_all_branches:
        statement = statement.where(Customer.branch_id.in_(principal.branch_ids))
    rows = (await db.scalars(statement.order_by(Customer.name))).all()
    return [_customer_response(row) for row in rows]


async def update_customer(
    db: AsyncSession,
    *,
    principal: Principal,
    customer_id: uuid.UUID,
    payload: CustomerUpdate,
) -> CustomerResponse:
    customer = await db.scalar(
        select(Customer).where(
            Customer.id == customer_id, Customer.tenant_id == principal.tenant_id
        )
    )
    if customer is None:
        raise AppError(code="CUSTOMER_NOT_FOUND", message="Customer not found.", status_code=404)
    _ensure_branch(principal, customer.branch_id)
    values = payload.model_dump(exclude_unset=True)
    for key, value in values.items():
        if key == "email" and value is not None:
            value = str(value).lower()
        if key == "gstin" and value is not None:
            value = value.upper()
        setattr(customer, key, value)
    customer.version += 1
    await db.commit()
    return _customer_response(customer)


async def ensure_invoice_for_sale(db: AsyncSession, *, principal: Principal, sale: Sale) -> Invoice:
    existing = await db.scalar(
        select(Invoice).where(Invoice.tenant_id == principal.tenant_id, Invoice.sale_id == sale.id)
    )
    if existing is not None:
        return existing
    branch = await db.scalar(
        select(Branch).where(Branch.id == sale.branch_id, Branch.tenant_id == principal.tenant_id)
    )
    if branch is None:
        raise AppError(code="BRANCH_NOT_FOUND", message="Branch not found.", status_code=404)
    issued_at = sale.completed_at or datetime.now(UTC)
    invoice_number, fiscal_year = await _next_document_number(
        db,
        tenant_id=principal.tenant_id,
        branch=branch,
        document_type="invoice",
        issued_at=issued_at,
    )
    invoice = Invoice(
        tenant_id=principal.tenant_id,
        branch_id=sale.branch_id,
        sale_id=sale.id,
        customer_id=None,
        invoice_number=invoice_number,
        fiscal_year=fiscal_year,
        status="issued",
        currency=sale.currency,
        subtotal=sale.subtotal,
        tax_total=sale.tax_total,
        total=sale.total,
        refunded_total=ZERO,
        issued_at=issued_at,
        created_by=principal.user_id,
    )
    db.add(invoice)
    await db.flush()
    db.add(
        PaymentRecord(
            tenant_id=principal.tenant_id,
            branch_id=sale.branch_id,
            sale_id=sale.id,
            invoice_id=invoice.id,
            kind="payment",
            amount=sale.total,
            reference=sale.payment_reference or sale.sale_number,
            status="pending",
            recorded_at=issued_at,
            reconciled_at=None,
            created_by=principal.user_id,
        )
    )
    return invoice


async def _invoice_response(db: AsyncSession, invoice: Invoice) -> InvoiceResponse:
    row = (
        await db.execute(
            select(Sale, Branch, User)
            .join(Branch, Branch.id == Sale.branch_id)
            .join(User, User.id == Sale.created_by)
            .where(Sale.id == invoice.sale_id)
        )
    ).one()
    sale, branch, employee = row
    customer = (
        await db.scalar(select(Customer).where(Customer.id == invoice.customer_id))
        if invoice.customer_id
        else None
    )
    lines = (
        await db.scalars(
            select(SaleLine).where(SaleLine.sale_id == sale.id).order_by(SaleLine.line_number)
        )
    ).all()
    return InvoiceResponse(
        id=invoice.id,
        invoice_number=invoice.invoice_number,
        fiscal_year=invoice.fiscal_year,
        branch_id=branch.id,
        branch_code=branch.code,
        branch_name=branch.name,
        branch_address=branch.address,
        sale_id=sale.id,
        sale_number=sale.sale_number,
        customer=_customer_response(customer) if customer else None,
        employee_id=employee.id,
        employee_name=employee.display_name,
        status=invoice.status,
        currency=invoice.currency,
        subtotal=invoice.subtotal,
        tax_total=invoice.tax_total,
        total=invoice.total,
        refunded_total=invoice.refunded_total,
        payment_reference=sale.payment_reference,
        issued_at=invoice.issued_at,
        lines=[
            InvoiceLineResponse(
                id=line.id,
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


async def list_invoices(
    db: AsyncSession,
    *,
    principal: Principal,
    branch_id: uuid.UUID | None,
    employee_id: uuid.UUID | None = None,
) -> list[InvoiceResponse]:
    if branch_id is not None:
        _ensure_branch(principal, branch_id)
    can_review_team = "performance.read" in principal.permissions
    effective_employee_id = employee_id if can_review_team else principal.user_id
    statement = (
        select(Invoice)
        .join(Sale, Sale.id == Invoice.sale_id)
        .where(
            Invoice.tenant_id == principal.tenant_id,
            Sale.tenant_id == principal.tenant_id,
            Sale.created_by == effective_employee_id,
        )
        if effective_employee_id is not None
        else select(Invoice).where(Invoice.tenant_id == principal.tenant_id)
    )
    if branch_id is not None:
        statement = statement.where(Invoice.branch_id == branch_id)
    elif not principal.scope_all_branches:
        statement = statement.where(Invoice.branch_id.in_(principal.branch_ids))
    invoices = (await db.scalars(statement.order_by(Invoice.issued_at.desc()).limit(200))).all()
    return [await _invoice_response(db, invoice) for invoice in invoices]


async def _ensure_invoice_visibility(
    db: AsyncSession, *, principal: Principal, invoice: Invoice
) -> Sale:
    sale = await db.scalar(
        select(Sale).where(
            Sale.id == invoice.sale_id,
            Sale.tenant_id == principal.tenant_id,
        )
    )
    if sale is None:
        raise AppError(code="SALE_NOT_FOUND", message="Sale not found.", status_code=404)
    if (
        sale.created_by != principal.user_id
        and not principal.has_permission("performance.read", invoice.branch_id)
    ):
        raise AppError(
            code="INVOICE_ACCESS_DENIED",
            message="Employees may only access invoices created from their own sales.",
            status_code=403,
        )
    return sale


async def issue_invoice_for_completed_sale(
    db: AsyncSession,
    *,
    principal: Principal,
    sale_id: uuid.UUID,
) -> InvoiceResponse:
    sale = await db.scalar(
        select(Sale).where(Sale.id == sale_id, Sale.tenant_id == principal.tenant_id)
    )
    if sale is None:
        raise AppError(code="SALE_NOT_FOUND", message="Sale not found.", status_code=404)
    _ensure_branch(principal, sale.branch_id)
    if (
        sale.created_by != principal.user_id
        and not principal.has_permission("performance.read", sale.branch_id)
    ):
        raise AppError(
            code="INVOICE_ACCESS_DENIED",
            message="Employees may only issue invoices for their own sales.",
            status_code=403,
        )
    if sale.status not in {"completed", "partially_returned", "returned"}:
        raise AppError(
            code="INVOICE_NOT_READY",
            message="An invoice can only be issued for a completed sale.",
            status_code=409,
        )
    invoice = await ensure_invoice_for_sale(db, principal=principal, sale=sale)
    await db.commit()
    return await _invoice_response(db, invoice)


async def get_invoice(
    db: AsyncSession, *, principal: Principal, invoice_id: uuid.UUID
) -> InvoiceResponse:
    invoice = await db.scalar(
        select(Invoice).where(Invoice.id == invoice_id, Invoice.tenant_id == principal.tenant_id)
    )
    if invoice is None:
        raise AppError(code="INVOICE_NOT_FOUND", message="Invoice not found.", status_code=404)
    _ensure_branch(principal, invoice.branch_id)
    await _ensure_invoice_visibility(db, principal=principal, invoice=invoice)
    return await _invoice_response(db, invoice)


async def assign_invoice_customer(
    db: AsyncSession,
    *,
    principal: Principal,
    invoice_id: uuid.UUID,
    customer_id: uuid.UUID | None,
) -> InvoiceResponse:
    invoice = await db.scalar(
        select(Invoice).where(Invoice.id == invoice_id, Invoice.tenant_id == principal.tenant_id)
    )
    if invoice is None:
        raise AppError(code="INVOICE_NOT_FOUND", message="Invoice not found.", status_code=404)
    _ensure_branch(principal, invoice.branch_id)
    await _ensure_invoice_visibility(db, principal=principal, invoice=invoice)
    if customer_id is not None:
        customer = await db.scalar(
            select(Customer).where(
                Customer.id == customer_id,
                Customer.tenant_id == principal.tenant_id,
                Customer.branch_id == invoice.branch_id,
                Customer.status == "active",
            )
        )
        if customer is None:
            raise AppError(
                code="CUSTOMER_NOT_FOUND",
                message="An active customer in this branch was not found.",
                status_code=404,
            )
    invoice.customer_id = customer_id
    invoice.version += 1
    await db.commit()
    return await _invoice_response(db, invoice)


async def create_refund(
    db: AsyncSession,
    *,
    principal: Principal,
    invoice_id: uuid.UUID,
    payload: RefundCreate,
    request_id: str,
    ip_address: str | None,
) -> CreditNoteResponse:
    invoice = await db.scalar(
        select(Invoice)
        .where(Invoice.id == invoice_id, Invoice.tenant_id == principal.tenant_id)
        .with_for_update()
    )
    if invoice is None:
        raise AppError(code="INVOICE_NOT_FOUND", message="Invoice not found.", status_code=404)
    _ensure_branch(principal, invoice.branch_id)
    await _ensure_invoice_visibility(db, principal=principal, invoice=invoice)
    if invoice.status in {"refunded", "voided"}:
        raise AppError(
            code="INVOICE_NOT_REFUNDABLE",
            message="This invoice cannot accept another refund.",
            status_code=409,
        )
    sale = await db.scalar(select(Sale).where(Sale.id == invoice.sale_id).with_for_update())
    branch = await db.scalar(select(Branch).where(Branch.id == invoice.branch_id))
    if sale is None or branch is None:
        raise AppError(code="SALE_NOT_FOUND", message="Sale not found.", status_code=404)
    requested_ids = {item.sale_line_id for item in payload.lines}
    if len(requested_ids) != len(payload.lines):
        raise AppError(
            code="DUPLICATE_REFUND_LINE",
            message="Each sale line may appear once per refund.",
            status_code=422,
        )
    sale_lines = (
        await db.scalars(
            select(SaleLine).where(SaleLine.sale_id == sale.id, SaleLine.id.in_(requested_ids))
        )
    ).all()
    if len(sale_lines) != len(payload.lines):
        raise AppError(
            code="REFUND_LINE_NOT_FOUND",
            message="A refund line does not belong to this invoice.",
            status_code=404,
        )
    already_rows = (
        await db.execute(
            select(
                CreditNoteLine.sale_line_id,
                func.coalesce(func.sum(CreditNoteLine.quantity), 0),
            )
            .join(CreditNote, CreditNote.id == CreditNoteLine.credit_note_id)
            .where(CreditNote.invoice_id == invoice.id)
            .group_by(CreditNoteLine.sale_line_id)
        )
    ).all()
    already = {line_id: Decimal(quantity) for line_id, quantity in already_rows}
    by_id = {line.id: line for line in sale_lines}
    subtotal = ZERO
    tax_total = ZERO
    calculated: list[tuple[SaleLine, Decimal, Decimal, Decimal]] = []
    for requested in payload.lines:
        line = by_id[requested.sale_line_id]
        if already.get(line.id, ZERO) + requested.quantity > line.quantity:
            raise AppError(
                code="REFUND_QUANTITY_EXCEEDED",
                message=f"Refund quantity exceeds sold quantity for {line.sku}.",
                status_code=409,
            )
        line_subtotal = _money(line.unit_price * requested.quantity)
        line_tax = _money(line_subtotal * line.tax_rate / Decimal("100"))
        subtotal += line_subtotal
        tax_total += line_tax
        calculated.append((line, requested.quantity, line_subtotal, line_tax))
    issued_at = datetime.now(UTC)
    note_number, _ = await _next_document_number(
        db,
        tenant_id=principal.tenant_id,
        branch=branch,
        document_type="credit_note",
        issued_at=issued_at,
    )
    note = CreditNote(
        tenant_id=principal.tenant_id,
        branch_id=invoice.branch_id,
        invoice_id=invoice.id,
        credit_note_number=note_number,
        reason=payload.reason,
        subtotal=_money(subtotal),
        tax_total=_money(tax_total),
        total=_money(subtotal + tax_total),
        issued_at=issued_at,
        created_by=principal.user_id,
    )
    db.add(note)
    await db.flush()
    response_lines: list[CreditNoteLineResponse] = []
    for line, quantity, line_subtotal, line_tax in calculated:
        line_total = _money(line_subtotal + line_tax)
        db.add(
            CreditNoteLine(
                tenant_id=principal.tenant_id,
                credit_note_id=note.id,
                sale_line_id=line.id,
                product_id=line.product_id,
                product_name=line.product_name,
                sku=line.sku,
                quantity=quantity,
                unit_price=line.unit_price,
                tax_amount=line_tax,
                line_total=line_total,
            )
        )
        balance = await db.scalar(
            select(InventoryBalance)
            .where(
                InventoryBalance.tenant_id == principal.tenant_id,
                InventoryBalance.branch_id == invoice.branch_id,
                InventoryBalance.location_id == line.location_id,
                InventoryBalance.product_id == line.product_id,
                InventoryBalance.lot_key == "",
                InventoryBalance.condition == "available",
            )
            .with_for_update()
        )
        if balance is None:
            balance = InventoryBalance(
                tenant_id=principal.tenant_id,
                branch_id=invoice.branch_id,
                location_id=line.location_id,
                product_id=line.product_id,
                lot_key="",
                condition="available",
                on_hand=ZERO,
                reserved=ZERO,
                average_cost=line.unit_cost_snapshot,
                version=1,
            )
            db.add(balance)
        balance.on_hand += quantity
        balance.version += 1
        db.add(
            StockMovement(
                tenant_id=principal.tenant_id,
                branch_id=invoice.branch_id,
                product_id=line.product_id,
                source_location_id=None,
                destination_location_id=line.location_id,
                movement_type="customer_return",
                quantity=quantity,
                unit_cost=line.unit_cost_snapshot,
                lot_key="",
                source_condition=None,
                destination_condition="available",
                reason=f"Credit note {note.credit_note_number}: {payload.reason}",
                source_document_type="credit_note",
                source_document_id=note.id,
                actor_id=principal.user_id,
                idempotency_key=f"credit-note:{note.id}:line:{line.id}",
                correlation_id=request_id,
                occurred_at=issued_at,
            )
        )
        response_lines.append(
            CreditNoteLineResponse(
                product_name=line.product_name,
                sku=line.sku,
                quantity=quantity,
                unit_price=line.unit_price,
                tax_amount=line_tax,
                line_total=line_total,
            )
        )
    invoice.refunded_total = _money(invoice.refunded_total + note.total)
    fully_refunded = invoice.refunded_total >= invoice.total
    invoice.status = "refunded" if fully_refunded else "partially_refunded"
    invoice.version += 1
    sale.status = "returned" if fully_refunded else "partially_returned"
    if fully_refunded:
        sale.payment_status = "refunded"
    sale.version += 1
    db.add(
        PaymentRecord(
            tenant_id=principal.tenant_id,
            branch_id=invoice.branch_id,
            sale_id=sale.id,
            invoice_id=invoice.id,
            kind="refund",
            amount=note.total,
            reference=payload.refund_reference,
            status="pending",
            recorded_at=issued_at,
            reconciled_at=None,
            created_by=principal.user_id,
        )
    )
    record_audit(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="billing.credit_note.issue",
        resource_type="credit_note",
        resource_id=str(note.id),
        outcome="success",
        request_id=request_id,
        ip_address=ip_address,
        branch_id=invoice.branch_id,
        actor_assignment_id=principal.assignment_id_for("sales.complete", invoice.branch_id),
        permission_code="sales.complete",
        correlation_id=request_id,
        details={"invoice_id": str(invoice.id), "total": str(note.total)},
    )
    add_outbox_event(
        db,
        tenant_id=principal.tenant_id,
        event_type="billing.credit_note.issued.v1",
        aggregate_type="invoice",
        aggregate_id=invoice.id,
        aggregate_version=invoice.version,
        payload={"credit_note_id": str(note.id), "total": str(note.total)},
        correlation_id=request_id,
        branch_id=invoice.branch_id,
    )
    await db.commit()
    return CreditNoteResponse(
        id=note.id,
        invoice_id=invoice.id,
        credit_note_number=note.credit_note_number,
        reason=note.reason,
        subtotal=note.subtotal,
        tax_total=note.tax_total,
        total=note.total,
        issued_at=note.issued_at,
        lines=response_lines,
    )


def _payment_response(row: PaymentRecord) -> PaymentResponse:
    return PaymentResponse(
        id=row.id,
        branch_id=row.branch_id,
        sale_id=row.sale_id,
        invoice_id=row.invoice_id,
        kind=row.kind,
        amount=row.amount,
        reference=row.reference,
        status=row.status,
        recorded_at=row.recorded_at,
        reconciled_at=row.reconciled_at,
    )


async def list_payments(
    db: AsyncSession, *, principal: Principal, branch_id: uuid.UUID | None
) -> list[PaymentResponse]:
    if branch_id is not None:
        _ensure_branch(principal, branch_id)
    can_review_team = "performance.read" in principal.permissions
    statement = select(PaymentRecord).where(PaymentRecord.tenant_id == principal.tenant_id)
    if not can_review_team:
        statement = statement.join(Sale, Sale.id == PaymentRecord.sale_id).where(
            Sale.tenant_id == principal.tenant_id,
            Sale.created_by == principal.user_id,
        )
    if branch_id is not None:
        statement = statement.where(PaymentRecord.branch_id == branch_id)
    elif not principal.scope_all_branches:
        statement = statement.where(PaymentRecord.branch_id.in_(principal.branch_ids))
    rows = (await db.scalars(statement.order_by(PaymentRecord.recorded_at.desc()).limit(300))).all()
    return [_payment_response(row) for row in rows]


async def reconcile_payment(
    db: AsyncSession,
    *,
    principal: Principal,
    payment_id: uuid.UUID,
    status: str,
) -> PaymentResponse:
    payment = await db.scalar(
        select(PaymentRecord).where(
            PaymentRecord.id == payment_id,
            PaymentRecord.tenant_id == principal.tenant_id,
        )
    )
    if payment is None:
        raise AppError(
            code="PAYMENT_NOT_FOUND", message="Payment record not found.", status_code=404
        )
    _ensure_branch(principal, payment.branch_id)
    sale = await db.scalar(
        select(Sale).where(
            Sale.id == payment.sale_id,
            Sale.tenant_id == principal.tenant_id,
        )
    )
    if sale is None:
        raise AppError(code="SALE_NOT_FOUND", message="Sale not found.", status_code=404)
    if (
        sale.created_by != principal.user_id
        and not principal.has_permission("performance.read", payment.branch_id)
    ):
        raise AppError(
            code="PAYMENT_ACCESS_DENIED",
            message="Employees may only reconcile payments from their own sales.",
            status_code=403,
        )
    payment.status = status
    payment.reconciled_at = datetime.now(UTC) if status == "reconciled" else None
    payment.version += 1
    await db.commit()
    return _payment_response(payment)
