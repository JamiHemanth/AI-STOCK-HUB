"""Create the initial StockHub operational schema.

This bootstrap migration deliberately uses the canonical SQLAlchemy metadata so
the first deploy cannot drift from the model registry. Subsequent migrations
must use explicit Alembic operations and should never recreate existing tables.
"""

from alembic import op
from stockhub import models  # noqa: F401 - imports every mapped model
from stockhub.core.database import Base

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
