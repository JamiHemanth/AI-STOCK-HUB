import uuid

from stockhub.modules.identity.dependencies import PermissionScope, Principal


def _principal(*scopes: PermissionScope) -> Principal:
    permissions = frozenset(permission for scope in scopes for permission in scope.permissions)
    return Principal(
        user_id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        session_id=uuid.uuid4(),
        display_name="Scoped user",
        email="scoped@example.com",
        permissions=permissions,
        branch_ids=frozenset(scope.branch_id for scope in scopes if scope.branch_id is not None),
        permission_scopes=scopes,
        csrf_hash="csrf-hash",
    )


def _scope(branch_id: uuid.UUID | None, *permissions: str) -> PermissionScope:
    return PermissionScope(
        assignment_id=uuid.uuid4(),
        role_id=uuid.uuid4(),
        branch_id=branch_id,
        permissions=frozenset(permissions),
    )


def test_permission_dependency_scope_does_not_leak_role_between_branches() -> None:
    manager_branch = uuid.uuid4()
    cashier_branch = uuid.uuid4()
    manager_scope = _scope(
        manager_branch,
        "employees.manage",
        "inventory.adjust",
    )
    cashier_scope = _scope(cashier_branch, "sales.create")
    principal = _principal(manager_scope, cashier_scope)

    manager_principal = principal.scoped_to_permissions("employees.manage")
    assert manager_principal.can_access_branch(manager_branch)
    assert not manager_principal.can_access_branch(cashier_branch)

    cashier_principal = principal.scoped_to_permissions("sales.create")
    assert cashier_principal.can_access_branch(cashier_branch)
    assert not cashier_principal.can_access_branch(manager_branch)


def test_company_scoped_permission_applies_to_every_branch() -> None:
    first_branch = uuid.uuid4()
    second_branch = uuid.uuid4()
    principal = _principal(_scope(None, "reports.company"))

    report_principal = principal.scoped_to_permissions("reports.company")
    assert report_principal.scope_all_branches
    assert report_principal.can_access_branch(first_branch)
    assert report_principal.can_access_branch(second_branch)


def test_assignment_snapshot_is_resolved_for_auditing() -> None:
    branch_id = uuid.uuid4()
    scope = _scope(branch_id, "inventory.adjust")
    principal = _principal(scope)

    assert principal.assignment_id_for("inventory.adjust", branch_id) == scope.assignment_id
    assert principal.assignment_id_for("inventory.adjust", uuid.uuid4()) is None
