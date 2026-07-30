import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.database import get_db
from stockhub.modules.identity.dependencies import Principal, require_any_permission
from stockhub.modules.reporting.schemas import BranchDetailReport, BranchSalesReport
from stockhub.modules.reporting.service import branch_detail_report, branch_sales_report

router = APIRouter(prefix="/reports", tags=["Reports"])


def _redact_company_profit(report: BranchSalesReport) -> BranchSalesReport:
    return report.model_copy(
        update={
            "branches": [
                branch.model_copy(
                    update={
                        "cost_of_goods": None,
                        "gross_profit": None,
                        "gross_margin": None,
                    }
                )
                for branch in report.branches
            ],
            "total_cost_of_goods": None,
            "total_gross_profit": None,
            "gross_margin": None,
        }
    )


def _redact_branch_profit(report: BranchDetailReport) -> BranchDetailReport:
    return report.model_copy(
        update={
            "cost_of_goods": None,
            "gross_profit": None,
            "gross_margin": None,
            "inventory_value": None,
            "products": [
                item.model_copy(
                    update={
                        "cost_of_goods": None,
                        "gross_profit": None,
                        "gross_margin": None,
                    }
                )
                for item in report.products
            ],
            "employees": [
                item.model_copy(
                    update={
                        "cost_of_goods": None,
                        "gross_profit": None,
                        "gross_margin": None,
                    }
                )
                for item in report.employees
            ],
            "inventory": [
                item.model_copy(update={"average_cost": None, "stock_value": None})
                for item in report.inventory
            ],
            "daily_sales": [
                item.model_copy(update={"profit": None}) for item in report.daily_sales
            ],
        }
    )


@router.get("/branches", response_model=BranchSalesReport)
async def branches(
    period_start: Annotated[date, Query()],
    period_end: Annotated[date, Query()],
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[
        Principal,
        Depends(require_any_permission("reports.company", "performance.read")),
    ],
    branch_id: uuid.UUID | None = None,
) -> BranchSalesReport:
    report = await branch_sales_report(
        db,
        principal=principal,
        period_start=period_start,
        period_end=period_end,
        branch_id=branch_id,
    )
    return (
        report
        if "branches.all" in principal.permissions
        else _redact_company_profit(report)
    )


@router.get("/branches/{branch_id}", response_model=BranchDetailReport)
async def branch_detail(
    branch_id: uuid.UUID,
    period_start: Annotated[date, Query()],
    period_end: Annotated[date, Query()],
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[
        Principal,
        Depends(require_any_permission("reports.company", "performance.read")),
    ],
) -> BranchDetailReport:
    report = await branch_detail_report(
        db,
        principal=principal,
        branch_id=branch_id,
        period_start=period_start,
        period_end=period_end,
    )
    return (
        report
        if "branches.all" in principal.permissions
        else _redact_branch_profit(report)
    )
