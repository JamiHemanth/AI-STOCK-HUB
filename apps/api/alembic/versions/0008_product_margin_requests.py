"""Add admin-owned product margins and branch product requests."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008_product_margin_requests"
down_revision = "0007_reporting_hierarchy"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "catalog_products",
        sa.Column(
            "cost_price",
            sa.Numeric(precision=19, scale=4),
            server_default="0",
            nullable=False,
        ),
    )
    op.add_column(
        "catalog_products",
        sa.Column(
            "margin_percent",
            sa.Numeric(precision=7, scale=4),
            server_default="0",
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "nonnegative_product_cost",
        "catalog_products",
        "cost_price >= 0",
    )
    op.create_check_constraint(
        "valid_product_margin",
        "catalog_products",
        "margin_percent >= 0 AND margin_percent <= 1000",
    )
    op.execute(
        """
        UPDATE catalog_products
        SET cost_price = selling_price,
            margin_percent = 0
        WHERE cost_price = 0
        """
    )
    op.create_table(
        "inventory_product_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("branch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("requested_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("product_name", sa.String(length=200), nullable=False),
        sa.Column("sku", sa.String(length=80), nullable=True),
        sa.Column("quantity", sa.Numeric(precision=20, scale=6), nullable=False),
        sa.Column("priority", sa.String(length=16), server_default="normal", nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="requested", nullable=False),
        sa.Column("admin_note", sa.String(length=500), nullable=True),
        sa.Column("reviewed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("quantity > 0", name="positive_product_request_quantity"),
        sa.CheckConstraint(
            "priority IN ('low', 'normal', 'high', 'urgent')",
            name="valid_product_request_priority",
        ),
        sa.CheckConstraint(
            "status IN ('requested', 'approved', 'rejected', 'fulfilled')",
            name="valid_product_request_status",
        ),
        sa.ForeignKeyConstraint(["branch_id"], ["org_branches.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["product_id"], ["catalog_products.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["requested_by"], ["identity_users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["identity_users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["tenant_id"], ["org_tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in ("tenant_id", "branch_id", "requested_by", "product_id", "status"):
        op.create_index(
            f"ix_inventory_product_requests_{column}",
            "inventory_product_requests",
            [column],
        )
    op.execute(
        """
        DELETE FROM access_role_permissions role_permission
        USING access_roles role, access_permissions permission
        WHERE role_permission.role_id = role.id
          AND role_permission.permission_id = permission.id
          AND role.code = 'branch_manager'
          AND permission.code = 'catalog.write'
        """
    )


def downgrade() -> None:
    op.execute(
        """
        INSERT INTO access_role_permissions (role_id, permission_id)
        SELECT role.id, permission.id
        FROM access_roles role
        CROSS JOIN access_permissions permission
        WHERE role.code = 'branch_manager'
          AND permission.code = 'catalog.write'
        ON CONFLICT DO NOTHING
        """
    )
    op.drop_table("inventory_product_requests")
    op.drop_constraint("valid_product_margin", "catalog_products", type_="check")
    op.drop_constraint("nonnegative_product_cost", "catalog_products", type_="check")
    op.drop_column("catalog_products", "margin_percent")
    op.drop_column("catalog_products", "cost_price")
