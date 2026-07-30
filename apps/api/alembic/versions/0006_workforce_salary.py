"""Add role-scoped workforce salary."""

import sqlalchemy as sa
from alembic import op

revision = "0006_workforce_salary"
down_revision = "0005_structural_security"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "workforce_employee_profiles",
        sa.Column(
            "annual_salary",
            sa.Numeric(precision=19, scale=4),
            server_default="0",
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "nonnegative_annual_salary",
        "workforce_employee_profiles",
        "annual_salary >= 0",
    )
    op.execute(
        """
        INSERT INTO workforce_employee_profiles (
            id, tenant_id, user_id, branch_id, employee_number, job_title,
            hired_on, annual_salary, created_by, version, created_at, updated_at
        )
        SELECT
            gen_random_uuid(), aa.tenant_id, aa.user_id, aa.branch_id,
            'MGR-' || upper(left(replace(aa.user_id::text, '-', ''), 12)),
            'Branch Manager', current_date, 0,
            coalesce(aa.assigned_by, aa.user_id), 1, now(), now()
        FROM access_assignments aa
        JOIN access_roles role ON role.id = aa.role_id
        WHERE role.code = 'branch_manager'
          AND aa.branch_id IS NOT NULL
          AND aa.status = 'active'
          AND aa.valid_until IS NULL
          AND NOT EXISTS (
              SELECT 1
              FROM workforce_employee_profiles profile
              WHERE profile.tenant_id = aa.tenant_id
                AND profile.user_id = aa.user_id
          )
        """
    )


def downgrade() -> None:
    op.drop_constraint(
        "nonnegative_annual_salary",
        "workforce_employee_profiles",
        type_="check",
    )
    op.drop_column("workforce_employee_profiles", "annual_salary")
