"""Add effective-dated access scope and structured governance foundations."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005_structural_security"
down_revision = "0004_operations_completion"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "access_assignments",
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("branch_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("manager_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("is_primary", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        sa.Column(
            "valid_from", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("assigned_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "status IN ('active', 'inactive', 'revoked')",
            name="valid_status",
        ),
        sa.CheckConstraint(
            "valid_until IS NULL OR valid_until > valid_from",
            name="valid_period",
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["org_tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["identity_users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["role_id"], ["access_roles.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["branch_id"], ["org_branches.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["manager_user_id"], ["identity_users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["assigned_by"], ["identity_users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in (
        "tenant_id",
        "user_id",
        "role_id",
        "branch_id",
        "manager_user_id",
        "valid_until",
        "assigned_by",
    ):
        op.create_index(
            f"ix_access_assignments_{column}",
            "access_assignments",
            [column],
        )
    op.create_index(
        "ix_access_assignments_active_user_scope",
        "access_assignments",
        ["tenant_id", "user_id", "branch_id", "status"],
    )

    op.execute(
        """
        INSERT INTO access_assignments (
            id, tenant_id, user_id, role_id, branch_id, manager_user_id,
            is_primary, status, valid_from, valid_until, assigned_by,
            created_at, updated_at
        )
        SELECT
            gen_random_uuid(), tenant_id, user_id, role_id, branch_id, NULL,
            TRUE, 'active', created_at, NULL, NULL, created_at, updated_at
        FROM access_user_roles
        """
    )

    op.create_table(
        "governance_reason_codes",
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("domain", sa.String(length=60), nullable=False),
        sa.Column("code", sa.String(length=60), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("requires_note", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("requires_evidence", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("requires_approval", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "status IN ('active', 'inactive', 'archived')",
            name="valid_status",
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["org_tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "domain", "code", name="uq_governance_reason_code"),
    )
    op.create_index(
        "ix_governance_reason_codes_tenant_id",
        "governance_reason_codes",
        ["tenant_id"],
    )
    op.create_index(
        "ix_governance_reason_codes_domain",
        "governance_reason_codes",
        ["domain"],
    )

    op.create_table(
        "catalog_branch_product_policies",
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("branch_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("product_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("is_available", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("selling_price", sa.Numeric(19, 4), nullable=True),
        sa.Column("minimum_price", sa.Numeric(19, 4), nullable=True),
        sa.Column("reorder_point", sa.Numeric(20, 6), server_default="0", nullable=False),
        sa.Column("safety_stock", sa.Numeric(20, 6), server_default="0", nullable=False),
        sa.Column("maximum_stock", sa.Numeric(20, 6), server_default="0", nullable=False),
        sa.Column("lead_time_days", sa.Integer(), server_default="0", nullable=False),
        sa.Column("handling_policy", sa.String(length=500), nullable=True),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint(
            "selling_price IS NULL OR selling_price >= 0",
            name="nonnegative_price",
        ),
        sa.CheckConstraint(
            "minimum_price IS NULL OR minimum_price >= 0",
            name="nonnegative_minimum_price",
        ),
        sa.CheckConstraint(
            "reorder_point >= 0 AND safety_stock >= 0 AND maximum_stock >= 0",
            name="nonnegative_stock_policy",
        ),
        sa.CheckConstraint(
            "maximum_stock = 0 OR maximum_stock >= safety_stock",
            name="valid_stock_range",
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["org_tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["branch_id"], ["org_branches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["catalog_products.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["updated_by"], ["identity_users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id",
            "branch_id",
            "product_id",
            name="uq_catalog_branch_product_policy",
        ),
    )
    for column in ("tenant_id", "branch_id", "product_id"):
        op.create_index(
            f"ix_catalog_branch_product_policies_{column}",
            "catalog_branch_product_policies",
            [column],
        )

    op.add_column(
        "audit_logs",
        sa.Column("actor_assignment_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "audit_logs",
        sa.Column("branch_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column("audit_logs", sa.Column("permission_code", sa.String(120), nullable=True))
    op.add_column("audit_logs", sa.Column("correlation_id", sa.String(100), nullable=True))
    op.add_column("audit_logs", sa.Column("reason_code", sa.String(60), nullable=True))
    op.add_column("audit_logs", sa.Column("policy_version", sa.Integer(), nullable=True))
    op.add_column(
        "audit_logs",
        sa.Column("before_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "audit_logs",
        sa.Column("after_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.create_foreign_key(
        "fk_audit_logs_actor_assignment_id_access_assignments",
        "audit_logs",
        "access_assignments",
        ["actor_assignment_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_audit_logs_branch_id_org_branches",
        "audit_logs",
        "org_branches",
        ["branch_id"],
        ["id"],
        ondelete="SET NULL",
    )
    for column in (
        "actor_assignment_id",
        "branch_id",
        "permission_code",
        "correlation_id",
        "reason_code",
    ):
        op.create_index(f"ix_audit_logs_{column}", "audit_logs", [column])

    op.add_column(
        "platform_outbox_events",
        sa.Column("branch_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_platform_outbox_events_branch_id_org_branches",
        "platform_outbox_events",
        "org_branches",
        ["branch_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_platform_outbox_events_branch_id",
        "platform_outbox_events",
        ["branch_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_platform_outbox_events_branch_id",
        table_name="platform_outbox_events",
    )
    op.drop_constraint(
        "fk_platform_outbox_events_branch_id_org_branches",
        "platform_outbox_events",
        type_="foreignkey",
    )
    op.drop_column("platform_outbox_events", "branch_id")

    for column in (
        "reason_code",
        "correlation_id",
        "permission_code",
        "branch_id",
        "actor_assignment_id",
    ):
        op.drop_index(f"ix_audit_logs_{column}", table_name="audit_logs")
    op.drop_constraint(
        "fk_audit_logs_branch_id_org_branches",
        "audit_logs",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_audit_logs_actor_assignment_id_access_assignments",
        "audit_logs",
        type_="foreignkey",
    )
    for column in (
        "after_data",
        "before_data",
        "policy_version",
        "reason_code",
        "correlation_id",
        "permission_code",
        "branch_id",
        "actor_assignment_id",
    ):
        op.drop_column("audit_logs", column)

    op.drop_table("catalog_branch_product_policies")
    op.drop_table("governance_reason_codes")
    op.drop_table("access_assignments")
