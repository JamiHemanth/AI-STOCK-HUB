"""Add the sales and operational POS tables."""

from alembic import op
from stockhub import models  # noqa: F401
from stockhub.core.database import Base

revision = "0002_sales_schema"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    bind = op.get_bind()
    for table in ("sales_order_lines", "sales_orders"):
        bind.exec_driver_sql(f'DROP TABLE IF EXISTS "{table}" CASCADE')
