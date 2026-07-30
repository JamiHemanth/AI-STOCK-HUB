import uuid
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.errors import AppError
from stockhub.core.security import hash_password
from stockhub.modules.access.models import AccessAssignment, Role, UserRole
from stockhub.modules.audit.service import record_audit
from stockhub.modules.identity.dependencies import Principal
from stockhub.modules.identity.models import User, UserBranch
from stockhub.modules.organization.models import Branch
from stockhub.modules.sales.models import Sale, SaleLine
from stockhub.modules.workforce.models import EmployeeProfile, SalesTarget
from stockhub.modules.workforce.schemas import (
    CopilotRequest,
    CopilotResponse,
    EmployeeCreate,
    EmployeeResponse,
    EmployeeUpdate,
    PerformanceMetric,
    PerformanceResponse,
    TargetResponse,
    TargetUpsert,
)

ZERO = Decimal("0")
PERCENT = Decimal("0.01")


def _attainment(actual: Decimal | int, target: Decimal | int) -> Decimal:
    actual_value = Decimal(actual)
    target_value = Decimal(target)
    if target_value <= 0:
        return ZERO
    return (actual_value * Decimal("100") / target_value).quantize(PERCENT, rounding=ROUND_HALF_UP)


def _overall(values: list[tuple[Decimal | int, Decimal | int]]) -> Decimal:
    configured = [_attainment(actual, target) for actual, target in values if Decimal(target) > 0]
    if not configured:
        return ZERO
    return (sum(configured, ZERO) / len(configured)).quantize(PERCENT, rounding=ROUND_HALF_UP)


def _period_bounds(period_start: date, period_end: date) -> tuple[datetime, datetime]:
    start = datetime.combine(period_start, time.min, tzinfo=UTC)
    end = datetime.combine(period_end + timedelta(days=1), time.min, tzinfo=UTC)
    return start, end


def _ensure_branch_access(principal: Principal, branch_id: uuid.UUID) -> None:
    if not principal.can_access_branch(branch_id):
        raise AppError(
            code="BRANCH_ACCESS_DENIED", message="Branch access denied.", status_code=403
        )


def _employee_response(profile: EmployeeProfile, user: User, branch: Branch) -> EmployeeResponse:
    return EmployeeResponse(
        profile_id=profile.id,
        user_id=user.id,
        branch_id=branch.id,
        branch_code=branch.code,
        branch_name=branch.name,
        email=user.email,
        display_name=user.display_name,
        employee_number=profile.employee_number,
        job_title=profile.job_title,
        status=user.status,
        hired_on=profile.hired_on,
        annual_salary=profile.annual_salary,
    )


async def _ensure_direct_report(
    db: AsyncSession,
    *,
    principal: Principal,
    user_id: uuid.UUID,
) -> AccessAssignment:
    assignment = await db.scalar(
        select(AccessAssignment)
        .join(Role, Role.id == AccessAssignment.role_id)
        .where(
            AccessAssignment.tenant_id == principal.tenant_id,
            AccessAssignment.user_id == user_id,
            AccessAssignment.manager_user_id == principal.user_id,
            AccessAssignment.status == "active",
            AccessAssignment.valid_until.is_(None),
            Role.deleted_at.is_(None),
            Role.code.in_(("branch_manager", "employee")),
        )
    )
    if assignment is None:
        raise AppError(
            code="REPORTING_HIERARCHY_DENIED",
            message=(
                "You can manage targets, salary, and profile details only for "
                "your direct reports."
            ),
            status_code=403,
        )
    return assignment


async def create_employee(
    db: AsyncSession,
    *,
    principal: Principal,
    payload: EmployeeCreate,
    request_id: str,
    ip_address: str | None,
) -> EmployeeResponse:
    if principal.scope_all_branches:
        raise AppError(
            code="MANAGER_WORKFLOW_REQUIRED",
            message="Branch employees must be created and managed by their branch manager.",
            status_code=403,
        )
    _ensure_branch_access(principal, payload.branch_id)
    branch = await db.scalar(
        select(Branch).where(
            Branch.id == payload.branch_id,
            Branch.tenant_id == principal.tenant_id,
            Branch.status == "active",
            Branch.deleted_at.is_(None),
        )
    )
    if branch is None:
        raise AppError(code="BRANCH_NOT_FOUND", message="Branch not found.", status_code=404)

    email = str(payload.email).strip().lower()
    existing_user = await db.scalar(
        select(User.id).where(User.tenant_id == principal.tenant_id, User.email == email)
    )
    existing_number = await db.scalar(
        select(EmployeeProfile.id).where(
            EmployeeProfile.tenant_id == principal.tenant_id,
            EmployeeProfile.employee_number == payload.employee_number.strip().upper(),
        )
    )
    if existing_user is not None:
        raise AppError(
            code="EMPLOYEE_EMAIL_EXISTS",
            message="An account with this email already exists.",
            status_code=409,
        )
    if existing_number is not None:
        raise AppError(
            code="EMPLOYEE_NUMBER_EXISTS",
            message="This employee number is already in use.",
            status_code=409,
        )

    employee_role = await db.scalar(
        select(Role).where(
            Role.tenant_id == principal.tenant_id,
            Role.code == "employee",
            Role.deleted_at.is_(None),
        )
    )
    if employee_role is None:
        raise AppError(
            code="EMPLOYEE_ROLE_MISSING",
            message="The employee role has not been configured.",
            status_code=409,
        )

    user = User(
        tenant_id=principal.tenant_id,
        email=email,
        display_name=payload.display_name.strip(),
        password_hash=hash_password(payload.temporary_password),
        employee_code_hash=hash_password(payload.employee_code),
        status="active",
        email_verified_at=datetime.now(UTC),
    )
    db.add(user)
    await db.flush()
    assigned_at = datetime.now(UTC)
    profile = EmployeeProfile(
        tenant_id=principal.tenant_id,
        user_id=user.id,
        branch_id=branch.id,
        employee_number=payload.employee_number.strip().upper(),
        job_title=payload.job_title.strip(),
        hired_on=payload.hired_on,
        created_by=principal.user_id,
    )
    db.add_all(
        [
            profile,
            UserBranch(tenant_id=principal.tenant_id, user_id=user.id, branch_id=branch.id),
            UserRole(
                tenant_id=principal.tenant_id,
                user_id=user.id,
                role_id=employee_role.id,
                branch_id=branch.id,
            ),
            AccessAssignment(
                tenant_id=principal.tenant_id,
                user_id=user.id,
                role_id=employee_role.id,
                branch_id=branch.id,
                manager_user_id=principal.user_id,
                is_primary=True,
                status="active",
                valid_from=assigned_at,
                valid_until=None,
                assigned_by=principal.user_id,
            ),
        ]
    )
    await db.flush()
    record_audit(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="workforce.employee.create",
        resource_type="employee",
        resource_id=str(user.id),
        outcome="success",
        request_id=request_id,
        ip_address=ip_address,
        details={
            "branch_id": str(branch.id),
            "employee_number": profile.employee_number,
            "email": user.email,
        },
        branch_id=branch.id,
        actor_assignment_id=principal.assignment_id_for("employees.manage", branch.id),
        permission_code="employees.manage",
    )
    await db.commit()
    return _employee_response(profile, user, branch)


async def list_employees(
    db: AsyncSession, *, principal: Principal, branch_id: uuid.UUID | None
) -> list[EmployeeResponse]:
    if branch_id is not None:
        _ensure_branch_access(principal, branch_id)
    statement = (
        select(EmployeeProfile, User, Branch)
        .join(User, User.id == EmployeeProfile.user_id)
        .join(Branch, Branch.id == EmployeeProfile.branch_id)
        .where(
            EmployeeProfile.tenant_id == principal.tenant_id,
            User.deleted_at.is_(None),
            Branch.deleted_at.is_(None),
        )
    )
    direct_report = exists(
        select(AccessAssignment.id)
        .where(
            AccessAssignment.tenant_id == principal.tenant_id,
            AccessAssignment.user_id == EmployeeProfile.user_id,
            AccessAssignment.manager_user_id == principal.user_id,
            AccessAssignment.status == "active",
            AccessAssignment.valid_until.is_(None),
        )
    )
    statement = statement.where(direct_report)
    if branch_id is not None:
        statement = statement.where(EmployeeProfile.branch_id == branch_id)
    elif not principal.scope_all_branches:
        statement = statement.where(EmployeeProfile.branch_id.in_(principal.branch_ids))
    rows = (await db.execute(statement.order_by(Branch.name, User.display_name))).all()
    return [_employee_response(profile, user, branch) for profile, user, branch in rows]


async def update_employee(
    db: AsyncSession,
    *,
    principal: Principal,
    user_id: uuid.UUID,
    payload: EmployeeUpdate,
    request_id: str,
    ip_address: str | None,
) -> EmployeeResponse:
    row = (
        await db.execute(
            select(EmployeeProfile, User, Branch)
            .join(User, User.id == EmployeeProfile.user_id)
            .join(Branch, Branch.id == EmployeeProfile.branch_id)
            .where(
                EmployeeProfile.tenant_id == principal.tenant_id,
                EmployeeProfile.user_id == user_id,
                User.deleted_at.is_(None),
            )
            .with_for_update()
        )
    ).one_or_none()
    if row is None:
        raise AppError(code="EMPLOYEE_NOT_FOUND", message="Employee not found.", status_code=404)
    profile, user, current_branch = row
    await _ensure_direct_report(db, principal=principal, user_id=user.id)
    _ensure_branch_access(principal, current_branch.id)

    next_branch = current_branch
    if payload.branch_id is not None and payload.branch_id != current_branch.id:
        _ensure_branch_access(principal, payload.branch_id)
        next_branch = await db.scalar(
            select(Branch).where(
                Branch.id == payload.branch_id,
                Branch.tenant_id == principal.tenant_id,
                Branch.status == "active",
                Branch.deleted_at.is_(None),
            )
        )
        if next_branch is None:
            raise AppError(code="BRANCH_NOT_FOUND", message="Branch not found.", status_code=404)
        assignment = await db.scalar(
            select(UserBranch).where(
                UserBranch.tenant_id == principal.tenant_id,
                UserBranch.user_id == user.id,
                UserBranch.branch_id == current_branch.id,
            )
        )
        if assignment is not None:
            await db.delete(assignment)
        db.add(
            UserBranch(
                tenant_id=principal.tenant_id,
                user_id=user.id,
                branch_id=next_branch.id,
            )
        )
        roles = (
            await db.scalars(
                select(UserRole).where(
                    UserRole.tenant_id == principal.tenant_id,
                    UserRole.user_id == user.id,
                    UserRole.branch_id == current_branch.id,
                )
            )
        ).all()
        for role_assignment in roles:
            role_assignment.branch_id = next_branch.id
        transferred_at = datetime.now(UTC)
        scoped_assignments = (
            await db.scalars(
                select(AccessAssignment)
                .where(
                    AccessAssignment.tenant_id == principal.tenant_id,
                    AccessAssignment.user_id == user.id,
                    AccessAssignment.branch_id == current_branch.id,
                    AccessAssignment.status == "active",
                    AccessAssignment.valid_until.is_(None),
                )
                .with_for_update()
            )
        ).all()
        for scoped_assignment in scoped_assignments:
            scoped_assignment.status = "inactive"
            scoped_assignment.valid_until = transferred_at
            db.add(
                AccessAssignment(
                    tenant_id=scoped_assignment.tenant_id,
                    user_id=scoped_assignment.user_id,
                    role_id=scoped_assignment.role_id,
                    branch_id=next_branch.id,
                    manager_user_id=principal.user_id,
                    is_primary=scoped_assignment.is_primary,
                    status="active",
                    valid_from=transferred_at,
                    valid_until=None,
                    assigned_by=principal.user_id,
                )
            )
        profile.branch_id = next_branch.id
        target_rows = (
            await db.scalars(
                select(SalesTarget).where(
                    SalesTarget.tenant_id == principal.tenant_id,
                    SalesTarget.user_id == user.id,
                    SalesTarget.period_end >= date.today(),
                )
            )
        ).all()
        for target in target_rows:
            target.branch_id = next_branch.id
            target.version += 1

    if payload.display_name is not None:
        user.display_name = payload.display_name.strip()
    if payload.job_title is not None:
        profile.job_title = payload.job_title.strip()
    if payload.annual_salary is not None:
        profile.annual_salary = payload.annual_salary
    if payload.status is not None and payload.status != user.status:
        user.status = payload.status
        user.token_version += 1
    user.version += 1
    profile.version += 1
    record_audit(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="workforce.employee.update",
        resource_type="employee",
        resource_id=str(user.id),
        outcome="success",
        request_id=request_id,
        ip_address=ip_address,
        details={
            "branch_id": str(profile.branch_id),
            "status": user.status,
            "job_title": profile.job_title,
            "annual_salary": str(profile.annual_salary),
        },
        branch_id=profile.branch_id,
        actor_assignment_id=principal.assignment_id_for("employees.manage", profile.branch_id),
        permission_code="employees.manage",
    )
    await db.commit()
    return _employee_response(profile, user, next_branch)


async def upsert_target(
    db: AsyncSession,
    *,
    principal: Principal,
    payload: TargetUpsert,
    request_id: str,
    ip_address: str | None,
) -> TargetResponse:
    profile = await db.scalar(
        select(EmployeeProfile).where(
            EmployeeProfile.tenant_id == principal.tenant_id,
            EmployeeProfile.user_id == payload.user_id,
        )
    )
    if profile is None:
        raise AppError(code="EMPLOYEE_NOT_FOUND", message="Employee not found.", status_code=404)
    await _ensure_direct_report(db, principal=principal, user_id=profile.user_id)
    _ensure_branch_access(principal, profile.branch_id)
    target = await db.scalar(
        select(SalesTarget).where(
            SalesTarget.tenant_id == principal.tenant_id,
            SalesTarget.user_id == payload.user_id,
            SalesTarget.period_start == payload.period_start,
            SalesTarget.period_end == payload.period_end,
        )
    )
    if target is None:
        target = SalesTarget(
            tenant_id=principal.tenant_id,
            user_id=profile.user_id,
            branch_id=profile.branch_id,
            period_start=payload.period_start,
            period_end=payload.period_end,
            revenue_target=payload.revenue_target,
            units_target=payload.units_target,
            transactions_target=payload.transactions_target,
            created_by=principal.user_id,
        )
        db.add(target)
    else:
        target.revenue_target = payload.revenue_target
        target.units_target = payload.units_target
        target.transactions_target = payload.transactions_target
        target.version += 1
    await db.flush()
    record_audit(
        db,
        tenant_id=principal.tenant_id,
        actor_id=principal.user_id,
        action="workforce.target.upsert",
        resource_type="sales_target",
        resource_id=str(target.id),
        outcome="success",
        request_id=request_id,
        ip_address=ip_address,
        details={
            "employee_id": str(profile.user_id),
            "period_start": str(payload.period_start),
            "period_end": str(payload.period_end),
        },
    )
    await db.commit()
    return TargetResponse(
        id=target.id,
        user_id=target.user_id,
        branch_id=target.branch_id,
        period_start=target.period_start,
        period_end=target.period_end,
        revenue_target=target.revenue_target,
        units_target=target.units_target,
        transactions_target=target.transactions_target,
    )


async def performance(
    db: AsyncSession,
    *,
    principal: Principal,
    period_start: date,
    period_end: date,
    branch_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
) -> PerformanceResponse:
    if period_end < period_start:
        raise AppError(
            code="INVALID_REPORT_PERIOD",
            message="The report end date must not be before its start date.",
            status_code=422,
        )
    if branch_id is not None:
        _ensure_branch_access(principal, branch_id)
    start_at, end_at = _period_bounds(period_start, period_end)
    sales = (
        select(
            Sale.created_by.label("user_id"),
            func.coalesce(func.sum(Sale.total), 0).label("revenue"),
            func.count(Sale.id).label("transactions"),
        )
        .where(
            Sale.tenant_id == principal.tenant_id,
            Sale.status == "completed",
            Sale.completed_at >= start_at,
            Sale.completed_at < end_at,
        )
        .group_by(Sale.created_by)
        .subquery()
    )
    units = (
        select(
            Sale.created_by.label("user_id"),
            func.coalesce(func.sum(SaleLine.quantity), 0).label("units"),
        )
        .join(SaleLine, SaleLine.sale_id == Sale.id)
        .where(
            Sale.tenant_id == principal.tenant_id,
            Sale.status == "completed",
            Sale.completed_at >= start_at,
            Sale.completed_at < end_at,
        )
        .group_by(Sale.created_by)
        .subquery()
    )
    statement = (
        select(
            EmployeeProfile,
            User,
            Branch,
            func.coalesce(sales.c.revenue, 0),
            func.coalesce(sales.c.transactions, 0),
            func.coalesce(units.c.units, 0),
            SalesTarget,
        )
        .join(User, User.id == EmployeeProfile.user_id)
        .join(Branch, Branch.id == EmployeeProfile.branch_id)
        .outerjoin(sales, sales.c.user_id == EmployeeProfile.user_id)
        .outerjoin(units, units.c.user_id == EmployeeProfile.user_id)
        .outerjoin(
            SalesTarget,
            (SalesTarget.user_id == EmployeeProfile.user_id)
            & (SalesTarget.tenant_id == principal.tenant_id)
            & (SalesTarget.period_start == period_start)
            & (SalesTarget.period_end == period_end),
        )
        .where(
            EmployeeProfile.tenant_id == principal.tenant_id,
            User.status == "active",
            User.deleted_at.is_(None),
        )
    )
    if user_id is not None:
        statement = statement.where(EmployeeProfile.user_id == user_id)
    if branch_id is not None:
        statement = statement.where(EmployeeProfile.branch_id == branch_id)
    elif not principal.scope_all_branches:
        statement = statement.where(EmployeeProfile.branch_id.in_(principal.branch_ids))
    rows = (await db.execute(statement)).all()

    metrics: list[PerformanceMetric] = []
    for profile, user, branch, revenue_value, transaction_value, units_value, target in rows:
        revenue = Decimal(revenue_value)
        transactions = int(transaction_value)
        sold_units = Decimal(units_value)
        revenue_target = Decimal(target.revenue_target) if target else ZERO
        units_target = Decimal(target.units_target) if target else ZERO
        transaction_target = int(target.transactions_target) if target else 0
        metrics.append(
            PerformanceMetric(
                rank=0,
                user_id=user.id,
                branch_id=branch.id,
                branch_code=branch.code,
                branch_name=branch.name,
                display_name=user.display_name,
                email=user.email,
                employee_number=profile.employee_number,
                job_title=profile.job_title,
                revenue=revenue,
                transactions=transactions,
                units=sold_units,
                revenue_target=revenue_target,
                units_target=units_target,
                transactions_target=transaction_target,
                revenue_attainment=_attainment(revenue, revenue_target),
                units_attainment=_attainment(sold_units, units_target),
                transactions_attainment=_attainment(transactions, transaction_target),
                overall_attainment=_overall(
                    [
                        (revenue, revenue_target),
                        (sold_units, units_target),
                        (transactions, transaction_target),
                    ]
                ),
            )
        )
    metrics.sort(
        key=lambda metric: (metric.overall_attainment, metric.revenue, metric.transactions),
        reverse=True,
    )
    for rank, metric in enumerate(metrics, start=1):
        metric.rank = rank
    return PerformanceResponse(
        period_start=period_start,
        period_end=period_end,
        employees=metrics,
        total_revenue=sum((metric.revenue for metric in metrics), ZERO),
        total_transactions=sum(metric.transactions for metric in metrics),
        total_units=sum((metric.units for metric in metrics), ZERO),
    )


async def answer_copilot(
    db: AsyncSession, *, principal: Principal, payload: CopilotRequest
) -> CopilotResponse:
    from stockhub.modules.workforce.assistant import answer_business_question

    return await answer_business_question(db, principal=principal, payload=payload)
