"""Secure request approval and link each approval to one stock movement."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0009_secure_request_stock"
down_revision = "0008_product_margin_requests"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "inventory_product_requests",
        sa.Column(
            "stock_movement_id",
            postgresql.UUID(as_uuid=True),
            nullable=True,
        ),
    )
    op.create_foreign_key(
        "fk_product_request_stock_movement",
        "inventory_product_requests",
        "inventory_stock_movements",
        ["stock_movement_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_unique_constraint(
        "uq_inventory_product_requests_stock_movement_id",
        "inventory_product_requests",
        ["stock_movement_id"],
    )
    op.create_index(
        "uq_inventory_open_request_product",
        "inventory_product_requests",
        ["tenant_id", "branch_id", "product_id"],
        unique=True,
        postgresql_where=sa.text(
            "status = 'requested' AND product_id IS NOT NULL"
        ),
    )
    op.create_index(
        "uq_inventory_open_request_name",
        "inventory_product_requests",
        ["tenant_id", "branch_id", sa.text("lower(product_name)")],
        unique=True,
        postgresql_where=sa.text(
            "status = 'requested' AND product_id IS NULL"
        ),
    )
    op.execute(
        """
        DELETE FROM access_role_permissions role_permission
        USING access_roles role, access_permissions permission
        WHERE role_permission.role_id = role.id
          AND role_permission.permission_id = permission.id
          AND role.code IN ('branch_manager', 'employee')
          AND permission.code = 'inventory.adjust'
        """
    )


def downgrade() -> None:
    op.execute(
        """
        INSERT INTO access_role_permissions (role_id, permission_id)
        SELECT role.id, permission.id
        FROM access_roles role
        CROSS JOIN access_permissions permission
        WHERE role.code IN ('branch_manager', 'employee')
          AND permission.code = 'inventory.adjust'
        ON CONFLICT DO NOTHING
        """
    )
    op.drop_index(
        "uq_inventory_open_request_name",
        table_name="inventory_product_requests",
    )
    op.drop_index(
        "uq_inventory_open_request_product",
        table_name="inventory_product_requests",
    )
    op.drop_constraint(
        "uq_inventory_product_requests_stock_movement_id",
        "inventory_product_requests",
        type_="unique",
    )
    op.drop_constraint(
        "fk_product_request_stock_movement",
        "inventory_product_requests",
        type_="foreignkey",
    )
    op.drop_column("inventory_product_requests", "stock_movement_id")
