import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class ApprovalActionResponse(BaseModel):
    request_id: uuid.UUID
    branch_id: uuid.UUID
    branch_code: str
    branch_name: str
    requester_name: str
    product_id: uuid.UUID | None
    product_name: str
    sku: str | None
    quantity: Decimal
    approved_quantity: Decimal | None
    priority: str
    reason: str
    request_status: str
    admin_note: str | None
    requested_at: datetime
    token_status: Literal["available", "expired", "used", "revoked", "request_closed"]
    expires_at: datetime
    action_available: bool


class ApprovalDecision(BaseModel):
    status: Literal["approved", "rejected"]
    product_id: uuid.UUID | None = None
    approved_quantity: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=20,
        decimal_places=6,
    )
    admin_note: str | None = Field(default=None, max_length=500)
