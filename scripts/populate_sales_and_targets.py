"""Create realistic July sales, bills, targets, and branch stock requests."""

import asyncio
import random
import uuid
from datetime import UTC, datetime

from reseed_requested_accounts import (
    BRANCH_EMAIL_LABELS,
    EMPLOYEES,
    MANAGERS,
    required_password,
)
from sqlalchemy import update
from stockhub.core.database import SessionFactory
from stockhub.modules.audit.models import AuditLog
from stockhub.modules.billing.models import Invoice, PaymentRecord
from stockhub.modules.inventory.models import StockMovement
from stockhub.modules.platform.models import OutboxEvent
from stockhub.modules.sales.models import Sale
from verify_requested_reset import csrf_headers, login, logout

REQUEST_PRODUCTS = {
    "BLR-001": ("TV-SN-55UHD", "12", "urgent"),
    "HYD-001": ("AUD-JB-FLIP", "15", "high"),
    "MAA-001": ("LTP-DL-IN14", "10", "high"),
}

SALE_DAYS = {
    "BLR-001": (2, 4, 6, 8, 10, 12, 14, 16, 18, 20),
    "HYD-001": (3, 5, 7, 9, 11, 13, 15, 17, 19, 21),
    "MAA-001": (6, 8, 10, 12, 14, 16, 18, 20, 22, 24),
}


async def set_branch_targets_and_request(
    branch_code: str,
    *,
    randomizer: random.Random,
) -> None:
    manager_seed = MANAGERS[branch_code]
    manager = await login(
        manager_seed["email"],
        required_password(manager_seed["password_env"]),
    )
    me_response = await manager.get("/auth/me")
    me_response.raise_for_status()
    branch_id = me_response.json()["branch_ids"][0]
    employees_response = await manager.get(
        "/workforce/employees",
        params={"branch_id": branch_id},
    )
    employees_response.raise_for_status()
    employees = employees_response.json()
    if len(employees) != 10:
        raise RuntimeError(f"{branch_code} does not have exactly 10 direct employees.")

    for employee in employees:
        revenue_target = randomizer.randrange(280_000, 620_001, 10_000)
        units_target = randomizer.randrange(10, 31)
        transactions_target = randomizer.randrange(6, 19)
        target_response = await manager.put(
            "/workforce/targets",
            headers=csrf_headers(manager),
            json={
                "user_id": employee["user_id"],
                "period_start": "2026-07-01",
                "period_end": "2026-07-31",
                "revenue_target": str(revenue_target),
                "units_target": str(units_target),
                "transactions_target": transactions_target,
            },
        )
        target_response.raise_for_status()

    products_response = await manager.get(
        "/products",
        params={"branch_id": branch_id, "limit": 100},
    )
    products_response.raise_for_status()
    products = products_response.json()["items"]
    request_sku, request_quantity, priority = REQUEST_PRODUCTS[branch_code]
    product = next(item for item in products if item["sku"] == request_sku)
    requests_response = await manager.get(
        "/inventory/product-requests",
        params={"branch_id": branch_id},
    )
    requests_response.raise_for_status()
    already_open = any(
        item["status"] == "requested" and item["product_id"] == product["id"]
        for item in requests_response.json()
    )
    if not already_open:
        create_request_response = await manager.post(
            "/inventory/product-requests",
            headers=csrf_headers(manager),
            json={
                "branch_id": branch_id,
                "product_id": product["id"],
                "product_name": product["name"],
                "sku": product["sku"],
                "quantity": request_quantity,
                "priority": priority,
                "reason": (
                    "Replenishment required after reviewing branch demand "
                    "and current stock cover"
                ),
            },
        )
        create_request_response.raise_for_status()
    await logout(manager)


async def create_employee_sale(
    *,
    branch_code: str,
    employee_index: int,
    employee_name: str,
) -> uuid.UUID | None:
    first_name = employee_name.split()[0]
    email_label = BRANCH_EMAIL_LABELS[branch_code]
    email = (
        f"{first_name.lower()}.{email_label}{employee_index:02d}"
        "@stockhub.example.com"
    )
    employee = await login(email, f"{first_name}@2006")
    me_response = await employee.get("/auth/me")
    me_response.raise_for_status()
    me = me_response.json()
    branch_id = me["branch_ids"][0]
    existing_invoices_response = await employee.get(
        "/billing/invoices",
        params={"branch_id": branch_id, "employee_id": me["user_id"]},
    )
    existing_invoices_response.raise_for_status()
    if existing_invoices_response.json():
        await logout(employee)
        return None

    products_response = await employee.get(
        "/products",
        params={"branch_id": branch_id, "limit": 100},
    )
    products_response.raise_for_status()
    inventory_response = await employee.get(
        "/inventory",
        params={"branch_id": branch_id, "limit": 100},
    )
    inventory_response.raise_for_status()
    balance_by_product = {
        item["product_id"]: item
        for item in inventory_response.json()["items"]
        if float(item["available"]) >= 3
    }
    products = [
        product
        for product in products_response.json()["items"]
        if product["id"] in balance_by_product
    ]
    products.sort(key=lambda item: item["sku"])
    first_product = products[(employee_index * 2 - 2) % len(products)]
    second_product = products[(employee_index * 2 - 1) % len(products)]

    customer_response = await employee.post(
        "/billing/customers",
        headers=csrf_headers(employee),
        json={
            "branch_id": branch_id,
            "name": f"{branch_code} Customer {employee_index:02d}",
            "email": (
                f"customer.{email_label}{employee_index:02d}@example.com"
            ),
            "phone": f"+919800{employee_index:06d}",
            "address": f"Customer delivery address for {branch_code}",
        },
    )
    customer_response.raise_for_status()
    customer = customer_response.json()

    sale_response = await employee.post(
        "/sales",
        headers=csrf_headers(employee),
        json={
            "branch_id": branch_id,
            "lines": [
                {
                    "product_id": first_product["id"],
                    "location_id": balance_by_product[first_product["id"]][
                        "location_id"
                    ],
                    "quantity": "1",
                },
                {
                    "product_id": second_product["id"],
                    "location_id": balance_by_product[second_product["id"]][
                        "location_id"
                    ],
                    "quantity": "1",
                },
            ],
        },
    )
    sale_response.raise_for_status()
    sale = sale_response.json()
    complete_headers = {
        **csrf_headers(employee),
        "Idempotency-Key": f"complete-{sale['id']}",
    }
    complete_response = await employee.post(
        f"/sales/{sale['id']}/complete",
        headers=complete_headers,
        json={"payment_reference": f"UPI-{branch_code}-{employee_index:03d}"},
    )
    complete_response.raise_for_status()

    invoices_response = await employee.get(
        "/billing/invoices",
        params={"branch_id": branch_id, "employee_id": me["user_id"]},
    )
    invoices_response.raise_for_status()
    invoice = next(
        item
        for item in invoices_response.json()
        if item["sale_id"] == sale["id"]
    )
    assign_response = await employee.patch(
        f"/billing/invoices/{invoice['id']}/customer",
        headers=csrf_headers(employee),
        json={"customer_id": customer["id"]},
    )
    assign_response.raise_for_status()
    await logout(employee)
    return uuid.UUID(sale["id"])


async def backdate_sale(
    sale_id: uuid.UUID,
    *,
    branch_code: str,
    employee_index: int,
    day: int,
) -> None:
    occurred_at = datetime(2026, 7, day, 10 + employee_index % 8, 15, tzinfo=UTC)
    sale_number = f"SALE-{branch_code}-{occurred_at:%Y%m%d}-{employee_index:03d}"
    async with SessionFactory() as db:
        await db.execute(
            update(Sale)
            .where(Sale.id == sale_id)
            .values(
                sale_number=sale_number,
                created_at=occurred_at,
                updated_at=occurred_at,
                completed_at=occurred_at,
            )
        )
        await db.execute(
            update(Invoice)
            .where(Invoice.sale_id == sale_id)
            .values(
                issued_at=occurred_at,
                created_at=occurred_at,
                updated_at=occurred_at,
            )
        )
        await db.execute(
            update(PaymentRecord)
            .where(PaymentRecord.sale_id == sale_id)
            .values(
                recorded_at=occurred_at,
                created_at=occurred_at,
                updated_at=occurred_at,
            )
        )
        await db.execute(
            update(StockMovement)
            .where(
                StockMovement.source_document_type == "sale",
                StockMovement.source_document_id == sale_id,
            )
            .values(occurred_at=occurred_at)
        )
        await db.execute(
            update(AuditLog)
            .where(
                AuditLog.resource_type == "sale",
                AuditLog.resource_id == str(sale_id),
            )
            .values(occurred_at=occurred_at)
        )
        await db.execute(
            update(OutboxEvent)
            .where(
                OutboxEvent.aggregate_type == "sale",
                OutboxEvent.aggregate_id == sale_id,
            )
            .values(occurred_at=occurred_at)
        )
        await db.commit()


async def main() -> None:
    randomizer = random.Random(20260727)  # noqa: S311 - deterministic demo targets
    for branch_code in MANAGERS:
        await set_branch_targets_and_request(
            branch_code,
            randomizer=randomizer,
        )

    created_sales = 0
    preserved_sales = 0
    for branch_code, employee_names in EMPLOYEES.items():
        for employee_index, employee_name in enumerate(employee_names, start=1):
            sale_id = await create_employee_sale(
                branch_code=branch_code,
                employee_index=employee_index,
                employee_name=employee_name,
            )
            if sale_id is None:
                preserved_sales += 1
            else:
                await backdate_sale(
                    sale_id,
                    branch_code=branch_code,
                    employee_index=employee_index,
                    day=SALE_DAYS[branch_code][employee_index - 1],
                )
                created_sales += 1
    print(
        f"Activity ready: {created_sales} new and {preserved_sales} preserved "
        "employee sales, 30 varied employee targets, and 3 pending branch stock requests."
    )


if __name__ == "__main__":
    asyncio.run(main())
