import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class SaleLineCreate(BaseModel):
    product_id: uuid.UUID
    location_id: uuid.UUID
    quantity: Decimal = Field(gt=0, max_digits=20, decimal_places=6)


class SaleCreate(BaseModel):
    branch_id: uuid.UUID
    lines: list[SaleLineCreate] = Field(min_length=1, max_length=200)


class SaleComplete(BaseModel):
    payment_reference: str = Field(min_length=3, max_length=200)


class SaleLineResponse(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    location_id: uuid.UUID
    product_name: str
    sku: str
    quantity: Decimal
    unit_price: Decimal
    tax_amount: Decimal
    line_total: Decimal


class SaleResponse(BaseModel):
    id: uuid.UUID
    sale_number: str
    branch_id: uuid.UUID
    status: str
    payment_status: str
    payment_reference: str | None
    currency: str
    subtotal: Decimal
    tax_total: Decimal
    total: Decimal
    version: int
    lines: list[SaleLineResponse]


class ReceiptLineResponse(BaseModel):
    product_id: uuid.UUID
    product_name: str
    sku: str
    quantity: Decimal
    unit_price: Decimal
    tax_rate: Decimal
    tax_amount: Decimal
    line_total: Decimal


class ReceiptResponse(BaseModel):
    sale_id: uuid.UUID
    receipt_number: str
    branch_id: uuid.UUID
    branch_name: str
    branch_code: str
    branch_address: str | None
    employee_name: str
    employee_email: str
    currency: str
    subtotal: Decimal
    tax_total: Decimal
    total: Decimal
    payment_status: str
    payment_reference: str | None
    completed_at: datetime
    verification_id: str
    lines: list[ReceiptLineResponse]
