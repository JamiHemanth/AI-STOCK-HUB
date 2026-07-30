import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class BranchSalesMetric(BaseModel):
    branch_id: uuid.UUID
    branch_code: str
    branch_name: str
    revenue: Decimal
    tax: Decimal
    completed_sales: int
    draft_sales: int
    units: Decimal
    average_sale: Decimal
    cost_of_goods: Decimal | None
    gross_profit: Decimal | None
    gross_margin: Decimal | None


class BranchSalesReport(BaseModel):
    period_start: date
    period_end: date
    branches: list[BranchSalesMetric]
    total_revenue: Decimal
    total_tax: Decimal
    total_completed_sales: int
    total_draft_sales: int
    total_units: Decimal
    total_cost_of_goods: Decimal | None
    total_gross_profit: Decimal | None
    gross_margin: Decimal | None


class ProductProfitMetric(BaseModel):
    product_id: uuid.UUID
    sku: str
    product_name: str
    units: Decimal
    net_sales: Decimal
    tax: Decimal
    revenue: Decimal
    cost_of_goods: Decimal | None
    gross_profit: Decimal | None
    gross_margin: Decimal | None
    revenue_share: Decimal


class EmployeeProfitMetric(BaseModel):
    user_id: uuid.UUID
    employee_number: str
    display_name: str
    job_title: str
    transactions: int
    units: Decimal
    net_sales: Decimal
    revenue: Decimal
    cost_of_goods: Decimal | None
    gross_profit: Decimal | None
    gross_margin: Decimal | None
    target_attainment: Decimal
    rank: int


class InventoryProfitMetric(BaseModel):
    product_id: uuid.UUID
    sku: str
    product_name: str
    on_hand: Decimal
    available: Decimal
    average_cost: Decimal | None
    stock_value: Decimal | None
    locations: int


class DailySalesMetric(BaseModel):
    day: date
    revenue: Decimal
    profit: Decimal | None
    transactions: int
    units: Decimal


class BranchDetailReport(BaseModel):
    branch_id: uuid.UUID
    branch_code: str
    branch_name: str
    address: str | None
    timezone: str
    period_start: date
    period_end: date
    revenue: Decimal
    net_sales: Decimal
    tax: Decimal
    cost_of_goods: Decimal | None
    gross_profit: Decimal | None
    gross_margin: Decimal | None
    completed_sales: int
    units: Decimal
    average_sale: Decimal
    inventory_units: Decimal
    inventory_value: Decimal | None
    products: list[ProductProfitMetric]
    employees: list[EmployeeProfitMetric]
    inventory: list[InventoryProfitMetric]
    daily_sales: list[DailySalesMetric]
