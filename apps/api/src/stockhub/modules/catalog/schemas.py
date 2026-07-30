import uuid
from decimal import Decimal

from pydantic import BaseModel, Field


class ProductCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9._-]+$")
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    category_id: uuid.UUID | None = None
    unit: str = Field(default="each", min_length=1, max_length=20)
    selling_price: Decimal | None = Field(default=None, ge=0, max_digits=19, decimal_places=4)
    cost_price: Decimal | None = Field(default=None, ge=0, max_digits=19, decimal_places=4)
    margin_percent: Decimal = Field(
        default=Decimal("0"),
        ge=0,
        le=1000,
        decimal_places=4,
    )
    tax_rate: Decimal = Field(default=Decimal("0"), ge=0, le=100, decimal_places=4)
    track_lots: bool = False
    track_expiry: bool = False
    identifiers: list[str] = Field(default_factory=list, max_length=20)
    all_branches: bool = True
    branch_ids: list[uuid.UUID] = Field(default_factory=list, max_length=100)
    initial_branch_id: uuid.UUID | None = None
    initial_quantity: Decimal = Field(
        default=Decimal("0"),
        ge=0,
        max_digits=20,
        decimal_places=6,
    )


class ProductPricingUpdate(BaseModel):
    cost_price: Decimal = Field(ge=0, max_digits=19, decimal_places=4)
    margin_percent: Decimal = Field(ge=0, le=1000, decimal_places=4)


class ProductBranchResponse(BaseModel):
    id: uuid.UUID
    code: str
    name: str


class ProductResponse(BaseModel):
    id: uuid.UUID
    sku: str
    name: str
    description: str | None
    category_id: uuid.UUID | None
    unit: str
    selling_price: Decimal
    cost_price: Decimal | None = None
    margin_percent: Decimal | None = None
    unit_profit: Decimal | None = None
    tax_rate: Decimal
    track_lots: bool
    track_expiry: bool
    is_active: bool
    version: int
    available_all_branches: bool = True
    branches: list[ProductBranchResponse] = Field(default_factory=list)


class ProductPage(BaseModel):
    items: list[ProductResponse]
    next_cursor: uuid.UUID | None
