import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class CustomerCreate(BaseModel):
    branch_id: uuid.UUID
    name: str = Field(min_length=2, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=7, max_length=30)
    gstin: str | None = Field(default=None, min_length=15, max_length=15)
    address: str | None = Field(default=None, max_length=500)


class CustomerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=7, max_length=30)
    gstin: str | None = Field(default=None, min_length=15, max_length=15)
    address: str | None = Field(default=None, max_length=500)
    status: Literal["active", "archived"] | None = None


class CustomerResponse(BaseModel):
    id: uuid.UUID
    branch_id: uuid.UUID
    customer_number: str
    name: str
    email: str | None
    phone: str | None
    gstin: str | None
    address: str | None
    status: str


class InvoiceCustomerAssign(BaseModel):
    customer_id: uuid.UUID | None


class InvoiceLineResponse(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    sku: str
    quantity: Decimal
    unit_price: Decimal
    tax_rate: Decimal
    tax_amount: Decimal
    line_total: Decimal


class InvoiceResponse(BaseModel):
    id: uuid.UUID
    invoice_number: str
    fiscal_year: str
    branch_id: uuid.UUID
    branch_code: str
    branch_name: str
    branch_address: str | None
    sale_id: uuid.UUID
    sale_number: str
    customer: CustomerResponse | None
    employee_id: uuid.UUID
    employee_name: str
    status: str
    currency: str
    subtotal: Decimal
    tax_total: Decimal
    total: Decimal
    refunded_total: Decimal
    payment_reference: str | None
    issued_at: datetime
    lines: list[InvoiceLineResponse]


class RefundLine(BaseModel):
    sale_line_id: uuid.UUID
    quantity: Decimal = Field(gt=0, max_digits=20, decimal_places=6)


class RefundCreate(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)
    refund_reference: str = Field(min_length=3, max_length=200)
    lines: list[RefundLine] = Field(min_length=1, max_length=200)


class CreditNoteLineResponse(BaseModel):
    product_name: str
    sku: str
    quantity: Decimal
    unit_price: Decimal
    tax_amount: Decimal
    line_total: Decimal


class CreditNoteResponse(BaseModel):
    id: uuid.UUID
    invoice_id: uuid.UUID
    credit_note_number: str
    reason: str
    subtotal: Decimal
    tax_total: Decimal
    total: Decimal
    issued_at: datetime
    lines: list[CreditNoteLineResponse]


class PaymentResponse(BaseModel):
    id: uuid.UUID
    branch_id: uuid.UUID
    sale_id: uuid.UUID
    invoice_id: uuid.UUID
    kind: str
    amount: Decimal
    reference: str
    status: str
    recorded_at: datetime
    reconciled_at: datetime | None


class PaymentReconcile(BaseModel):
    status: Literal["reconciled", "disputed"]
