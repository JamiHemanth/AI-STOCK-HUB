"""Backfill the administrator-manager-employee reporting hierarchy."""

from alembic import op

revision = "0007_reporting_hierarchy"
down_revision = "0006_workforce_salary"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE access_assignments AS manager
        SET manager_user_id = admin.user_id,
            updated_at = now()
        FROM access_roles AS manager_role,
             access_assignments AS admin,
             access_roles AS admin_role
        WHERE manager.role_id = manager_role.id
          AND manager_role.code = 'branch_manager'
          AND manager.status = 'active'
          AND manager.valid_until IS NULL
          AND manager.manager_user_id IS NULL
          AND admin.tenant_id = manager.tenant_id
          AND admin.role_id = admin_role.id
          AND admin_role.code = 'super_admin'
          AND admin.branch_id IS NULL
          AND admin.status = 'active'
          AND admin.valid_until IS NULL
        """
    )
    op.execute(
        """
        UPDATE access_assignments AS employee
        SET manager_user_id = manager.user_id,
            updated_at = now()
        FROM access_roles AS employee_role,
             access_assignments AS manager,
             access_roles AS manager_role
        WHERE employee.role_id = employee_role.id
          AND employee_role.code = 'employee'
          AND employee.status = 'active'
          AND employee.valid_until IS NULL
          AND employee.manager_user_id IS NULL
          AND manager.tenant_id = employee.tenant_id
          AND manager.branch_id = employee.branch_id
          AND manager.role_id = manager_role.id
          AND manager_role.code = 'branch_manager'
          AND manager.status = 'active'
          AND manager.valid_until IS NULL
        """
    )


def downgrade() -> None:
    # Reporting relationships may be edited after this migration; do not erase them.
    pass
