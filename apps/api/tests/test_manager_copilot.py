import uuid
from datetime import date
from decimal import Decimal
from typing import cast

import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from stockhub.modules.identity.dependencies import PermissionScope, Principal
from stockhub.modules.workforce.assistant import answer_manager_team_question
from stockhub.modules.workforce.schemas import (
    CopilotRequest,
    PerformanceMetric,
    PerformanceResponse,
)


def manager_principal(branch_id: uuid.UUID) -> Principal:
    return Principal(
        user_id=uuid.uuid4(),
        tenant_id=uuid.uuid4(),
        session_id=uuid.uuid4(),
        display_name="Branch Manager",
        email="manager@example.com",
        permissions=frozenset({"performance.read"}),
        branch_ids=frozenset({branch_id}),
        permission_scopes=(
            PermissionScope(
                assignment_id=uuid.uuid4(),
                role_id=uuid.uuid4(),
                branch_id=branch_id,
                permissions=frozenset({"performance.read"}),
            ),
        ),
        csrf_hash="",
    )


def employee_metric(
    *,
    branch_id: uuid.UUID,
    name: str,
    employee_number: str,
    rank: int,
    revenue: str,
    attainment: str,
) -> PerformanceMetric:
    return PerformanceMetric(
        rank=rank,
        user_id=uuid.uuid4(),
        branch_id=branch_id,
        branch_code="TEST-01",
        branch_name="Authorized Branch",
        display_name=name,
        email=f"{employee_number.casefold()}@example.com",
        employee_number=employee_number,
        job_title="Sales Associate",
        revenue=Decimal(revenue),
        transactions=4,
        units=Decimal("5"),
        revenue_target=Decimal("150000"),
        units_target=Decimal("8"),
        transactions_target=6,
        revenue_attainment=Decimal("80"),
        units_attainment=Decimal("62.5"),
        transactions_attainment=Decimal("66.67"),
        overall_attainment=Decimal(attainment),
    )


@pytest.mark.asyncio
async def test_manager_copilot_is_branch_scoped_and_employee_specific(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    branch_id = uuid.uuid4()
    principal = manager_principal(branch_id)
    employee = employee_metric(
        branch_id=branch_id,
        name="Priya Sharma",
        employee_number="EMP-17",
        rank=1,
        revenue="120000",
        attainment="69.72",
    )

    async def branch_performance(
        _db: AsyncSession,
        *,
        principal: Principal,
        period_start: date,
        period_end: date,
        branch_id: uuid.UUID | None = None,
        user_id: uuid.UUID | None = None,
    ) -> PerformanceResponse:
        assert principal.permissions == frozenset({"performance.read"})
        assert branch_id == employee.branch_id
        assert user_id is None
        return PerformanceResponse(
            period_start=period_start,
            period_end=period_end,
            employees=[employee],
            total_revenue=employee.revenue,
            total_transactions=employee.transactions,
            total_units=employee.units,
        )

    monkeypatch.setattr(
        "stockhub.modules.workforce.service.performance",
        branch_performance,
    )
    result = await answer_manager_team_question(
        cast(AsyncSession, None),
        principal=principal,
        payload=CopilotRequest(
            question="Show Priya Sharma EMP-17 sales and targets",
            period_start=date(2026, 7, 1),
            period_end=date(2026, 7, 31),
            branch_id=branch_id,
        ),
    )

    assert result.scope == "Authorized Branch employees only"
    assert result.provider == "langgraph/verified-manager-team"
    assert result.branch_count == 1
    assert result.workflow == [
        "scope_agent",
        "sales_agent",
        "target_agent",
        "evidence_agent",
    ]
    assert "Priya Sharma" in result.answer
    assert {item.label for item in result.evidence} >= {
        "Employee",
        "Sales",
        "Sales target",
        "Target attainment",
    }
    restricted_terms = ("salary", "profit", "margin", "cost")
    serialized = f"{result.answer} {result.model_dump_json()}".casefold()
    assert all(term not in serialized for term in restricted_terms)
