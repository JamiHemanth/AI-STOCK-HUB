import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class InventoryAdjustment(BaseModel):
    branch_id: uuid.UUID
    location_id: uuid.UUID
    product_id: uuid.UUID
    direction: Literal["in", "out"]
    quantity: Decimal = Field(gt=0, max_digits=20, decimal_places=6)
    unit_cost: Decimal = Field(default=Decimal("0"), ge=0, max_digits=19, decimal_places=4)
    condition: Literal["available", "quarantined", "damaged", "expired"] = "available"
    lot_key: str = Field(default="", max_length=100)
    reason: str = Field(min_length=3, max_length=500)

    @model_validator(mode="after")
    def require_cost_for_receipt(self) -> "InventoryAdjustment":
        if self.direction == "in" and self.condition == "available" and self.unit_cost <= 0:
            raise ValueError("available inbound stock requires a positive unit cost")
        return self


class InventoryBalanceResponse(BaseModel):
    id: uuid.UUID
    branch_id: uuid.UUID
    location_id: uuid.UUID
    product_id: uuid.UUID
    lot_key: str
    condition: str
    on_hand: Decimal
    reserved: Decimal
    available: Decimal
    average_cost: Decimal | None
    version: int


class InventoryPage(BaseModel):
    items: list[InventoryBalanceResponse]
    next_cursor: uuid.UUID | None


class InventorySummaryResponse(BaseModel):
    branch_id: uuid.UUID
    total_units: Decimal
    available_units: Decimal
    inventory_value: Decimal | None
    stocked_products: int
    low_stock_lines: int


class AdjustmentResponse(BaseModel):
    movement_id: uuid.UUID
    balance: InventoryBalanceResponse
    replayed: bool


class ProductRequestCreate(BaseModel):
    branch_id: uuid.UUID
    product_id: uuid.UUID | None = None
    product_name: str = Field(min_length=2, max_length=200)
    sku: str | None = Field(default=None, max_length=80)
    quantity: Decimal = Field(gt=0, max_digits=20, decimal_places=6)
    priority: Literal["low", "normal", "high", "urgent"] = "normal"
    reason: str = Field(min_length=3, max_length=500)


class ProductRequestUpdate(BaseModel):
    status: Literal["approved", "rejected"]
    product_id: uuid.UUID | None = None
    approved_quantity: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=20,
        decimal_places=6,
    )
    admin_note: str | None = Field(default=None, max_length=500)


class ProductRequestResponse(BaseModel):
    id: uuid.UUID
    branch_id: uuid.UUID
    branch_code: str
    branch_name: str
    requested_by: uuid.UUID
    requester_name: str
    product_id: uuid.UUID | None
    product_name: str
    sku: str | None
    quantity: Decimal
    approved_quantity: Decimal | None
    priority: str
    reason: str
    status: str
    admin_note: str | None
    reviewed_by: uuid.UUID | None
    reviewed_at: datetime | None
    stock_movement_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
