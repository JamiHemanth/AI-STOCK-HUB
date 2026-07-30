"""Add deduplicated branch/product low-stock email alerts."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0012_low_stock_email_alerts"
down_revision = "0011_secure_email_approvals"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "notification_low_stock_alerts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("branch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("recipient", sa.String(length=320), nullable=False),
        sa.Column("available_quantity", sa.Numeric(20, 6), nullable=False),
        sa.Column("threshold", sa.Numeric(20, 6), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="pending", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("first_detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'sending', 'sent', 'failed', 'cancelled')",
            name="ck_notification_low_stock_alerts_valid_low_stock_alert_status",
        ),
        sa.CheckConstraint(
            "available_quantity >= 0",
            name="ck_notification_low_stock_alerts_nonnegative_low_stock_available",
        ),
        sa.CheckConstraint(
            "threshold >= 0",
            name="ck_notification_low_stock_alerts_nonnegative_low_stock_threshold",
        ),
        sa.ForeignKeyConstraint(["branch_id"], ["org_branches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["catalog_products.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tenant_id"], ["org_tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in (
        "tenant_id",
        "branch_id",
        "product_id",
        "status",
        "next_attempt_at",
        "resolved_at",
    ):
        op.create_index(
            f"ix_notification_low_stock_alerts_{column}",
            "notification_low_stock_alerts",
            [column],
        )
    op.create_index(
        "uq_notification_active_low_stock_alert",
        "notification_low_stock_alerts",
        ["tenant_id", "branch_id", "product_id"],
        unique=True,
        postgresql_where=sa.text("resolved_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_table("notification_low_stock_alerts")
