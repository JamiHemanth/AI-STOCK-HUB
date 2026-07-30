import uuid
from datetime import date
from decimal import Decimal
from typing import cast

import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from stockhub.modules.identity.dependencies import PermissionScope, Principal
from stockhub.modules.workforce.assistant import answer_employee_question
from stockhub.modules.workforce.schemas import (
    CopilotRequest,
    PerformanceMetric,
    PerformanceResponse,
)


@pytest.mark.asyncio
async def test_employee_copilot_uses_only_personal_performance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user_id = uuid.uuid4()
    tenant_id = uuid.uuid4()
    branch_id = uuid.uuid4()
    role_id = uuid.uuid4()
    assignment_id = uuid.uuid4()
    principal = Principal(
        user_id=user_id,
        tenant_id=tenant_id,
        session_id=uuid.uuid4(),
        display_name="Personal Employee",
        email="employee@example.com",
        permissions=frozenset({"performance.self"}),
        branch_ids=frozenset({branch_id}),
        permission_scopes=(
            PermissionScope(
                assignment_id=assignment_id,
                role_id=role_id,
                branch_id=branch_id,
                permissions=frozenset({"performance.self"}),
            ),
        ),
        csrf_hash="",
    )
    metric = PerformanceMetric(
        rank=2,
        user_id=user_id,
        branch_id=branch_id,
        branch_code="TEST-01",
        branch_name="Authorized Branch",
        display_name="Personal Employee",
        email="employee@example.com",
        employee_number="EMP-01",
        job_title="Sales Associate",
        revenue=Decimal("120000"),
        transactions=4,
        units=Decimal("5"),
        revenue_target=Decimal("150000"),
        units_target=Decimal("8"),
        transactions_target=6,
        revenue_attainment=Decimal("80"),
        units_attainment=Decimal("62.5"),
        transactions_attainment=Decimal("66.67"),
        overall_attainment=Decimal("69.72"),
    )

    async def personal_performance(
        _db: AsyncSession,
        *,
        principal: Principal,
        period_start: date,
        period_end: date,
        branch_id: uuid.UUID | None = None,
        user_id: uuid.UUID | None = None,
    ) -> PerformanceResponse:
        assert principal.user_id == user_id
        assert branch_id is None
        return PerformanceResponse(
            period_start=period_start,
            period_end=period_end,
            employees=[metric],
            total_revenue=metric.revenue,
            total_transactions=metric.transactions,
            total_units=metric.units,
        )

    monkeypatch.setattr(
        "stockhub.modules.workforce.service.performance",
        personal_performance,
    )
    result = await answer_employee_question(
        cast(AsyncSession, None),
        principal=principal,
        payload=CopilotRequest(
            question="How am I performing?",
            period_start=date(2026, 7, 1),
            period_end=date(2026, 7, 31),
        ),
    )

    assert result.scope == "Personal Employee only"
    assert result.provider == "langgraph/verified-employee"
    assert result.branch_count == 1
    assert {item.value for item in result.evidence if item.label == "Employee"} == {
        "Personal Employee"
    }
    assert result.workflow == [
        "scope_agent",
        "sales_agent",
        "target_agent",
        "evidence_agent",
    ]
