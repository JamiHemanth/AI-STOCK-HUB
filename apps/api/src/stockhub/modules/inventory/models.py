import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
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


class InventoryBalance(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "inventory_balances"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "branch_id",
            "location_id",
            "product_id",
            "lot_key",
            "condition",
            name="uq_inventory_balance_dimension",
        ),
        CheckConstraint("on_hand >= 0", name="nonnegative_on_hand"),
        CheckConstraint("reserved >= 0", name="nonnegative_reserved"),
        CheckConstraint("reserved <= on_hand", name="reservation_within_on_hand"),
        CheckConstraint("average_cost >= 0", name="nonnegative_average_cost"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org_tenants.id", ondelete="CASCADE"), index=True
    )
    branch_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org_branches.id", ondelete="RESTRICT"), index=True
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("warehouse_locations.id", ondelete="RESTRICT"), index=True
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("catalog_products.id", ondelete="RESTRICT"), index=True
    )
    lot_key: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    condition: Mapped[str] = mapped_column(String(20), nullable=False, default="available")
    on_hand: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False, default=0)
    reserved: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False, default=0)
    average_cost: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=0)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    @property
    def available(self) -> Decimal:
        return self.on_hand - self.reserved if self.condition == "available" else Decimal("0")


class StockMovement(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "inventory_stock_movements"
    __table_args__ = (
        UniqueConstraint("tenant_id", "idempotency_key", name="uq_stock_movement_idempotency"),
        CheckConstraint("quantity > 0", name="positive_quantity"),
        CheckConstraint("unit_cost >= 0", name="nonnegative_unit_cost"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org_tenants.id", ondelete="RESTRICT"), index=True
    )
    branch_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org_branches.id", ondelete="RESTRICT"), index=True
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("catalog_products.id", ondelete="RESTRICT"), index=True
    )
    source_location_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("warehouse_locations.id", ondelete="RESTRICT"), index=True
    )
    destination_location_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("warehouse_locations.id", ondelete="RESTRICT"), index=True
    )
    movement_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=0)
    lot_key: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    source_condition: Mapped[str | None] = mapped_column(String(20))
    destination_condition: Mapped[str | None] = mapped_column(String(20))
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    source_document_type: Mapped[str] = mapped_column(String(60), nullable=False)
    source_document_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), index=True)
    actor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity_users.id", ondelete="RESTRICT"), index=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(100), nullable=False)
    correlation_id: Mapped[str | None] = mapped_column(String(100), index=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ProductRequest(UUIDPrimaryKeyMixin, TimestampMixin, VersionMixin, Base):
    __tablename__ = "inventory_product_requests"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="positive_product_request_quantity"),
        CheckConstraint(
            "priority IN ('low', 'normal', 'high', 'urgent')",
            name="valid_product_request_priority",
        ),
        CheckConstraint(
            "status IN ('requested', 'approved', 'rejected', 'fulfilled')",
            name="valid_product_request_status",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org_tenants.id", ondelete="CASCADE"), index=True
    )
    branch_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org_branches.id", ondelete="RESTRICT"), index=True
    )
    requested_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity_users.id", ondelete="RESTRICT"), index=True
    )
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("catalog_products.id", ondelete="SET NULL"),
        index=True,
    )
    product_name: Mapped[str] = mapped_column(String(200), nullable=False)
    sku: Mapped[str | None] = mapped_column(String(80))
    quantity: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    approved_quantity: Mapped[Decimal | None] = mapped_column(Numeric(20, 6))
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="normal")
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="requested", index=True)
    admin_note: Mapped[str | None] = mapped_column(String(500))
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity_users.id", ondelete="RESTRICT")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    stock_movement_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("inventory_stock_movements.id", ondelete="SET NULL"),
        unique=True,
    )
