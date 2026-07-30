import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from stockhub.core.database import Base
from stockhub.core.models import TimestampMixin, UUIDPrimaryKeyMixin, VersionMixin


class ReasonCode(UUIDPrimaryKeyMixin, TimestampMixin, VersionMixin, Base):
    """Tenant-controlled reason codes used instead of unreportable free text."""

    __tablename__ = "governance_reason_codes"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "domain",
            "code",
            name="uq_governance_reason_code",
        ),
        CheckConstraint(
            "status IN ('active', 'inactive', 'archived')",
            name="valid_status",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org_tenants.id", ondelete="CASCADE"), index=True
    )
    domain: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(60), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500))
    requires_note: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    requires_evidence: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    requires_approval: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
