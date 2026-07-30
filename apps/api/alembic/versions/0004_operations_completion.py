"""Add persistent assistant conversations and complete billing records."""

from alembic import op
from stockhub import models  # noqa: F401
from stockhub.core.database import Base

revision = "0004_operations_completion"
down_revision = "0003_workforce_reporting"
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    bind = op.get_bind()
    for table in (
        "billing_credit_note_lines",
        "billing_payment_records",
        "billing_credit_notes",
        "billing_invoices",
        "billing_document_sequences",
        "billing_customers",
        "workforce_assistant_messages",
        "workforce_assistant_conversations",
    ):
        bind.exec_driver_sql(f'DROP TABLE IF EXISTS "{table}" CASCADE')
