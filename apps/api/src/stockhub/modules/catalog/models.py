import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from stockhub.core.database import Base
from stockhub.core.models import TimestampMixin, UUIDPrimaryKeyMixin, VersionMixin


class Category(UUIDPrimaryKeyMixin, TimestampMixin, VersionMixin, Base):
    __tablename__ = "catalog_categories"
    __table_args__ = (
        UniqueConstraint("tenant_id", "code", name="uq_catalog_categories_tenant_code"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org_tenants.id", ondelete="CASCADE"), index=True
    )
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("catalog_categories.id", ondelete="RESTRICT"), index=True
    )
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Product(UUIDPrimaryKeyMixin, TimestampMixin, VersionMixin, Base):
    __tablename__ = "catalog_products"
    __table_args__ = (UniqueConstraint("tenant_id", "sku", name="uq_catalog_products_tenant_sku"),)

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org_tenants.id", ondelete="CASCADE"), index=True
    )
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("catalog_categories.id", ondelete="RESTRICT"), index=True
    )
    sku: Mapped[str] = mapped_column(String(80), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(String(2000))
    unit: Mapped[str] = mapped_column(String(20), nullable=False, default="each")
    selling_price: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    cost_price: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=0)
    margin_percent: Mapped[Decimal] = mapped_column(Numeric(7, 4), nullable=False, default=0)
    tax_rate: Mapped[Decimal] = mapped_column(Numeric(7, 4), nullable=False, default=0)
    track_lots: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    track_expiry: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ProductIdentifier(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "catalog_product_identifiers"
    __table_args__ = (
        UniqueConstraint("tenant_id", "value", name="uq_catalog_identifiers_tenant_value"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org_tenants.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("catalog_products.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    value: Mapped[str] = mapped_column(String(200), nullable=False)


class BranchProductPolicy(UUIDPrimaryKeyMixin, TimestampMixin, VersionMixin, Base):
    """Branch overrides for a company-owned product identity."""

    __tablename__ = "catalog_branch_product_policies"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "branch_id",
            "product_id",
            name="uq_catalog_branch_product_policy",
        ),
        CheckConstraint(
            "selling_price IS NULL OR selling_price >= 0",
            name="nonnegative_price",
        ),
        CheckConstraint(
            "minimum_price IS NULL OR minimum_price >= 0",
            name="nonnegative_minimum_price",
        ),
        CheckConstraint(
            "reorder_point >= 0 AND safety_stock >= 0 AND maximum_stock >= 0",
            name="nonnegative_stock_policy",
        ),
        CheckConstraint(
            "maximum_stock = 0 OR maximum_stock >= safety_stock",
            name="valid_stock_range",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org_tenants.id", ondelete="CASCADE"), index=True
    )
    branch_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org_branches.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("catalog_products.id", ondelete="CASCADE"), index=True
    )
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    selling_price: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    minimum_price: Mapped[Decimal | None] = mapped_column(Numeric(19, 4))
    reorder_point: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False, default=0)
    safety_stock: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False, default=0)
    maximum_stock: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False, default=0)
    lead_time_days: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    handling_policy: Mapped[str | None] = mapped_column(String(500))
    updated_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity_users.id", ondelete="RESTRICT")
    )
