"""Track the quantity actually approved for a manager product request."""

import sqlalchemy as sa
from alembic import op

revision = "0010_partial_fulfillment"
down_revision = "0009_secure_request_stock"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "inventory_product_requests",
        sa.Column("approved_quantity", sa.Numeric(20, 6), nullable=True),
    )
    op.create_check_constraint(
        "ck_inventory_product_requests_valid_approved_quantity",
        "inventory_product_requests",
        (
            "approved_quantity IS NULL OR "
            "(approved_quantity > 0 AND approved_quantity <= quantity)"
        ),
    )
    op.execute(
        """
        UPDATE inventory_product_requests
        SET approved_quantity = quantity
        WHERE status IN ('approved', 'fulfilled')
          AND stock_movement_id IS NOT NULL
        """
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_inventory_product_requests_valid_approved_quantity",
        "inventory_product_requests",
        type_="check",
    )
    op.drop_column("inventory_product_requests", "approved_quantity")
