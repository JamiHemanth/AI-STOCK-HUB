import uuid
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import case, distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.errors import AppError
from stockhub.modules.catalog.models import Product
from stockhub.modules.identity.dependencies import Principal
from stockhub.modules.identity.models import User
from stockhub.modules.inventory.models import InventoryBalance
from stockhub.modules.organization.models import Branch
from stockhub.modules.reporting.schemas import (
    BranchDetailReport,
    BranchSalesMetric,
    BranchSalesReport,
    DailySalesMetric,
    EmployeeProfitMetric,
    InventoryProfitMetric,
    ProductProfitMetric,
)
from stockhub.modules.sales.models import Sale, SaleLine
from stockhub.modules.workforce.models import EmployeeProfile, SalesTarget

ZERO = Decimal("0")
MONEY = Decimal("0.01")
PERCENT = Decimal("0.01")


def _period_bounds(period_start: date, period_end: date) -> tuple[datetime, datetime]:
    return (
        datetime.combine(period_start, time.min, tzinfo=UTC),
        datetime.combine(period_end + timedelta(days=1), time.min, tzinfo=UTC),
    )


def _margin(profit: Decimal, net_sales: Decimal) -> Decimal:
    if net_sales <= 0:
        return ZERO
    return (profit * Decimal("100") / net_sales).quantize(PERCENT, rounding=ROUND_HALF_UP)


async def branch_sales_report(
    db: AsyncSession,
    *,
    principal: Principal,
    period_start: date,
    period_end: date,
    branch_id: uuid.UUID | None = None,
) -> BranchSalesReport:
    if period_end < period_start:
        raise AppError(
            code="INVALID_REPORT_PERIOD",
            message="The report end date must not be before its start date.",
            status_code=422,
        )
    if branch_id is not None and not principal.can_access_branch(branch_id):
        raise AppError(
            code="BRANCH_ACCESS_DENIED", message="Branch access denied.", status_code=403
        )
    start_at, end_at = _period_bounds(period_start, period_end)
    sales = (
        select(
            Sale.branch_id,
            func.coalesce(
                func.sum(case((Sale.status == "completed", Sale.total), else_=0)), 0
            ).label("revenue"),
            func.coalesce(
                func.sum(case((Sale.status == "completed", Sale.tax_total), else_=0)), 0
            ).label("tax"),
            func.count(case((Sale.status == "completed", Sale.id))).label("completed_sales"),
            func.count(case((Sale.status == "draft", Sale.id))).label("draft_sales"),
        )
        .where(
            Sale.tenant_id == principal.tenant_id,
            Sale.created_at >= start_at,
            Sale.created_at < end_at,
        )
        .group_by(Sale.branch_id)
        .subquery()
    )
    units = (
        select(
            Sale.branch_id,
            func.coalesce(func.sum(SaleLine.quantity), 0).label("units"),
        )
        .join(SaleLine, SaleLine.sale_id == Sale.id)
        .where(
            Sale.tenant_id == principal.tenant_id,
            Sale.status == "completed",
            Sale.completed_at >= start_at,
            Sale.completed_at < end_at,
        )
        .group_by(Sale.branch_id)
        .subquery()
    )
    costs = (
        select(
            Sale.branch_id,
            func.coalesce(func.sum(SaleLine.unit_cost_snapshot * SaleLine.quantity), 0).label(
                "cost_of_goods"
            ),
            func.coalesce(func.sum(SaleLine.unit_price * SaleLine.quantity), 0).label("net_sales"),
        )
        .join(SaleLine, SaleLine.sale_id == Sale.id)
        .where(
            Sale.tenant_id == principal.tenant_id,
            Sale.status == "completed",
            Sale.completed_at >= start_at,
            Sale.completed_at < end_at,
        )
        .group_by(Sale.branch_id)
        .subquery()
    )
    statement = (
        select(
            Branch,
            func.coalesce(sales.c.revenue, 0),
            func.coalesce(sales.c.tax, 0),
            func.coalesce(sales.c.completed_sales, 0),
            func.coalesce(sales.c.draft_sales, 0),
            func.coalesce(units.c.units, 0),
            func.coalesce(costs.c.cost_of_goods, 0),
            func.coalesce(costs.c.net_sales, 0),
        )
        .outerjoin(sales, sales.c.branch_id == Branch.id)
        .outerjoin(units, units.c.branch_id == Branch.id)
        .outerjoin(costs, costs.c.branch_id == Branch.id)
        .where(
            Branch.tenant_id == principal.tenant_id,
            Branch.status == "active",
            Branch.deleted_at.is_(None),
        )
    )
    if branch_id is not None:
        statement = statement.where(Branch.id == branch_id)
    elif not principal.scope_all_branches:
        statement = statement.where(Branch.id.in_(principal.branch_ids))
    rows = (await db.execute(statement.order_by(Branch.name))).all()
    metrics: list[BranchSalesMetric] = []
    for (
        branch,
        revenue_value,
        tax_value,
        completed_value,
        draft_value,
        unit_value,
        cost_value,
        net_sales_value,
    ) in rows:
        revenue = Decimal(revenue_value)
        cost_of_goods = Decimal(cost_value)
        net_sales = Decimal(net_sales_value)
        gross_profit = net_sales - cost_of_goods
        completed = int(completed_value)
        average = (
            (revenue / completed).quantize(MONEY, rounding=ROUND_HALF_UP) if completed else ZERO
        )
        metrics.append(
            BranchSalesMetric(
                branch_id=branch.id,
                branch_code=branch.code,
                branch_name=branch.name,
                revenue=revenue,
                tax=Decimal(tax_value),
                completed_sales=completed,
                draft_sales=int(draft_value),
                units=Decimal(unit_value),
                average_sale=average,
                cost_of_goods=cost_of_goods,
                gross_profit=gross_profit,
                gross_margin=_margin(gross_profit, net_sales),
            )
        )
    total_cost = sum((metric.cost_of_goods for metric in metrics), ZERO)
    total_profit = sum((metric.gross_profit for metric in metrics), ZERO)
    total_net_sales = sum((metric.revenue - metric.tax for metric in metrics), ZERO)
    return BranchSalesReport(
        period_start=period_start,
        period_end=period_end,
        branches=metrics,
        total_revenue=sum((metric.revenue for metric in metrics), ZERO),
        total_tax=sum((metric.tax for metric in metrics), ZERO),
        total_completed_sales=sum(metric.completed_sales for metric in metrics),
        total_draft_sales=sum(metric.draft_sales for metric in metrics),
        total_units=sum((metric.units for metric in metrics), ZERO),
        total_cost_of_goods=total_cost,
        total_gross_profit=total_profit,
        gross_margin=_margin(total_profit, total_net_sales),
    )


async def branch_detail_report(
    db: AsyncSession,
    *,
    principal: Principal,
    branch_id: uuid.UUID,
    period_start: date,
    period_end: date,
) -> BranchDetailReport:
    if period_end < period_start:
        raise AppError(
            code="INVALID_REPORT_PERIOD",
            message="The report end date must not be before its start date.",
            status_code=422,
        )
    if not principal.can_access_branch(branch_id):
        raise AppError(
            code="BRANCH_ACCESS_DENIED", message="Branch access denied.", status_code=403
        )
    branch = await db.scalar(
        select(Branch).where(
            Branch.id == branch_id,
            Branch.tenant_id == principal.tenant_id,
            Branch.status == "active",
            Branch.deleted_at.is_(None),
        )
    )
    if branch is None:
        raise AppError(code="BRANCH_NOT_FOUND", message="Branch not found.", status_code=404)
    start_at, end_at = _period_bounds(period_start, period_end)
    sales_filter = (
        Sale.tenant_id == principal.tenant_id,
        Sale.branch_id == branch_id,
        Sale.status == "completed",
        Sale.completed_at >= start_at,
        Sale.completed_at < end_at,
    )

    product_rows = (
        await db.execute(
            select(
                SaleLine.product_id,
                SaleLine.sku,
                SaleLine.product_name,
                func.sum(SaleLine.quantity),
                func.sum(SaleLine.unit_price * SaleLine.quantity),
                func.sum(SaleLine.tax_amount),
                func.sum(SaleLine.line_total),
                func.sum(SaleLine.unit_cost_snapshot * SaleLine.quantity),
            )
            .join(Sale, Sale.id == SaleLine.sale_id)
            .where(*sales_filter)
            .group_by(SaleLine.product_id, SaleLine.sku, SaleLine.product_name)
            .order_by(func.sum(SaleLine.line_total).desc())
        )
    ).all()
    total_revenue = sum((Decimal(row[6]) for row in product_rows), ZERO)
    products: list[ProductProfitMetric] = []
    for (
        product_id,
        sku,
        product_name,
        unit_value,
        net_sales_value,
        tax_value,
        revenue_value,
        cost_value,
    ) in product_rows:
        net_sales = Decimal(net_sales_value)
        revenue = Decimal(revenue_value)
        cost = Decimal(cost_value)
        profit = net_sales - cost
        share = (
            (revenue * Decimal("100") / total_revenue).quantize(PERCENT)
            if total_revenue > 0
            else ZERO
        )
        products.append(
            ProductProfitMetric(
                product_id=product_id,
                sku=sku,
                product_name=product_name,
                units=Decimal(unit_value),
                net_sales=net_sales,
                tax=Decimal(tax_value),
                revenue=revenue,
                cost_of_goods=cost,
                gross_profit=profit,
                gross_margin=_margin(profit, net_sales),
                revenue_share=share,
            )
        )

    employee_rows = (
        await db.execute(
            select(
                User,
                EmployeeProfile,
                func.count(distinct(Sale.id)),
                func.sum(SaleLine.quantity),
                func.sum(SaleLine.unit_price * SaleLine.quantity),
                func.sum(SaleLine.line_total),
                func.sum(SaleLine.unit_cost_snapshot * SaleLine.quantity),
                SalesTarget,
            )
            .join(Sale, Sale.created_by == User.id)
            .join(SaleLine, SaleLine.sale_id == Sale.id)
            .join(EmployeeProfile, EmployeeProfile.user_id == User.id)
            .outerjoin(
                SalesTarget,
                (SalesTarget.user_id == User.id)
                & (SalesTarget.period_start == period_start)
                & (SalesTarget.period_end == period_end),
            )
            .where(*sales_filter)
            .group_by(User.id, EmployeeProfile.id, SalesTarget.id)
            .order_by(func.sum(SaleLine.line_total).desc())
        )
    ).all()
    employees: list[EmployeeProfitMetric] = []
    for rank, (
        user,
        profile,
        transaction_value,
        unit_value,
        net_sales_value,
        revenue_value,
        cost_value,
        target,
    ) in enumerate(employee_rows, start=1):
        net_sales = Decimal(net_sales_value)
        cost = Decimal(cost_value)
        profit = net_sales - cost
        target_attainment = (
            (Decimal(revenue_value) * Decimal("100") / Decimal(target.revenue_target)).quantize(
                PERCENT
            )
            if target is not None and Decimal(target.revenue_target) > 0
            else ZERO
        )
        employees.append(
            EmployeeProfitMetric(
                user_id=user.id,
                employee_number=profile.employee_number,
                display_name=user.display_name,
                job_title=profile.job_title,
                transactions=int(transaction_value),
                units=Decimal(unit_value),
                net_sales=net_sales,
                revenue=Decimal(revenue_value),
                cost_of_goods=cost,
                gross_profit=profit,
                gross_margin=_margin(profit, net_sales),
                target_attainment=target_attainment,
                rank=rank,
            )
        )

    inventory_rows = (
        await db.execute(
            select(
                Product.id,
                Product.sku,
                Product.name,
                func.sum(InventoryBalance.on_hand),
                func.sum(
                    case(
                        (
                            InventoryBalance.condition == "available",
                            InventoryBalance.on_hand - InventoryBalance.reserved,
                        ),
                        else_=0,
                    )
                ),
                func.avg(InventoryBalance.average_cost),
                func.sum(InventoryBalance.on_hand * InventoryBalance.average_cost),
                func.count(distinct(InventoryBalance.location_id)),
            )
            .join(Product, Product.id == InventoryBalance.product_id)
            .where(
                InventoryBalance.tenant_id == principal.tenant_id,
                InventoryBalance.branch_id == branch_id,
                Product.deleted_at.is_(None),
            )
            .group_by(Product.id, Product.sku, Product.name)
            .order_by(func.sum(InventoryBalance.on_hand * InventoryBalance.average_cost).desc())
        )
    ).all()
    inventory = [
        InventoryProfitMetric(
            product_id=product_id,
            sku=sku,
            product_name=product_name,
            on_hand=Decimal(on_hand),
            available=Decimal(available),
            average_cost=Decimal(average_cost),
            stock_value=Decimal(stock_value),
            locations=int(location_count),
        )
        for (
            product_id,
            sku,
            product_name,
            on_hand,
            available,
            average_cost,
            stock_value,
            location_count,
        ) in inventory_rows
    ]

    daily_rows = (
        await db.execute(
            select(
                func.date(Sale.completed_at),
                func.sum(SaleLine.line_total),
                func.sum((SaleLine.unit_price - SaleLine.unit_cost_snapshot) * SaleLine.quantity),
                func.count(distinct(Sale.id)),
                func.sum(SaleLine.quantity),
            )
            .join(SaleLine, SaleLine.sale_id == Sale.id)
            .where(*sales_filter)
            .group_by(func.date(Sale.completed_at))
            .order_by(func.date(Sale.completed_at))
        )
    ).all()
    daily_sales = [
        DailySalesMetric(
            day=day,
            revenue=Decimal(revenue),
            profit=Decimal(profit),
            transactions=int(transactions),
            units=Decimal(units),
        )
        for day, revenue, profit, transactions, units in daily_rows
    ]

    completed_sales = await db.scalar(select(func.count(Sale.id)).where(*sales_filter))
    net_sales = sum((product.net_sales for product in products), ZERO)
    tax = sum((product.tax for product in products), ZERO)
    cost_of_goods = sum((product.cost_of_goods for product in products), ZERO)
    gross_profit = net_sales - cost_of_goods
    transaction_count = int(completed_sales or 0)
    inventory_units = sum((item.on_hand for item in inventory), ZERO)
    inventory_value = sum((item.stock_value for item in inventory), ZERO)
    return BranchDetailReport(
        branch_id=branch.id,
        branch_code=branch.code,
        branch_name=branch.name,
        address=branch.address,
        timezone=branch.timezone,
        period_start=period_start,
        period_end=period_end,
        revenue=net_sales + tax,
        net_sales=net_sales,
        tax=tax,
        cost_of_goods=cost_of_goods,
        gross_profit=gross_profit,
        gross_margin=_margin(gross_profit, net_sales),
        completed_sales=transaction_count,
        units=sum((product.units for product in products), ZERO),
        average_sale=(
            ((net_sales + tax) / transaction_count).quantize(MONEY) if transaction_count else ZERO
        ),
        inventory_units=inventory_units,
        inventory_value=inventory_value,
        products=products,
        employees=employees,
        inventory=inventory,
        daily_sales=daily_sales,
    )
