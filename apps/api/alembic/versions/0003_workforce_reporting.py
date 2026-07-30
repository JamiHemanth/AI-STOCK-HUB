"""Add workforce profiles and employee sales targets."""

from alembic import op
from stockhub import models  # noqa: F401
from stockhub.core.database import Base

revision = "0003_workforce_reporting"
down_revision = "0002_sales_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    bind = op.get_bind()
    for table in ("workforce_sales_targets", "workforce_employee_profiles"):
        bind.exec_driver_sql(f'DROP TABLE IF EXISTS "{table}" CASCADE')
