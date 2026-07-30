"""Authenticate the reset accounts and exercise the stock allocation workflow."""

import asyncio
import os

import httpx
from reseed_requested_accounts import (
    ADMIN,
    BRANCH_EMAIL_LABELS,
    EMPLOYEES,
    MANAGERS,
    required_password,
)

API_URL = "http://localhost:8000/api/v1"


async def login(email: str, password: str) -> httpx.AsyncClient:
    client = httpx.AsyncClient(base_url=API_URL, timeout=30)
    response = await client.post(
        "/auth/login",
        json={
            "tenant": "stockhub",
            "email": email,
            "password": password,
            "device_id": f"reset-verification-{email}",
        },
    )
    response.raise_for_status()
    return client


def csrf_headers(client: httpx.AsyncClient) -> dict[str, str]:
    csrf = client.cookies.get("stockhub_csrf")
    if not csrf:
        raise RuntimeError("Authenticated session did not receive a CSRF cookie.")
    return {"X-CSRF-Token": csrf}


async def logout(client: httpx.AsyncClient) -> None:
    response = await client.post("/auth/logout", headers=csrf_headers(client))
    response.raise_for_status()
    await client.aclose()


async def verify_all_credentials() -> None:
    credentials: list[tuple[str, str, str]] = [
        (
            ADMIN["email"],
            required_password(ADMIN["password_env"]),
            "branches.all",
        )
    ]
    credentials.extend(
        (
            manager["email"],
            required_password(manager["password_env"]),
            "performance.read",
        )
        for manager in MANAGERS.values()
    )
    for branch_code, names in EMPLOYEES.items():
        label = BRANCH_EMAIL_LABELS[branch_code]
        credentials.extend(
            (
                f"{name.split()[0].lower()}.{label}{index:02d}@stockhub.example.com",
                f"{name.split()[0]}@2006",
                "performance.self",
            )
            for index, name in enumerate(names, start=1)
        )

    for email, password, required_permission in credentials:
        client = await login(email, password)
        response = await client.get("/auth/me")
        response.raise_for_status()
        permissions = response.json()["permissions"]
        if required_permission not in permissions:
            raise RuntimeError(f"{email} is missing {required_permission}.")
        await logout(client)
    print(f"Credential verification passed for {len(credentials)} accounts.")


async def exercise_stock_workflow() -> None:
    admin = await login(
        ADMIN["email"],
        required_password(ADMIN["password_env"]),
    )
    branches_response = await admin.get("/branches")
    branches_response.raise_for_status()
    branches = {item["code"]: item for item in branches_response.json()}
    products_response = await admin.get("/products", params={"limit": 100})
    products_response.raise_for_status()
    products = products_response.json()["items"]

    opening_product = next(
        (item for item in products if item["sku"] == "ACC-GAN-100W"),
        None,
    )
    if opening_product is None:
        create_response = await admin.post(
            "/products",
            headers=csrf_headers(admin),
            json={
                "sku": "ACC-GAN-100W",
                "name": "100W USB-C GaN Fast Charger",
                "description": "Compact 100W multi-port USB-C fast charger.",
                "unit": "each",
                "cost_price": "2200",
                "margin_percent": "30",
                "tax_rate": "18",
                "identifiers": ["8901000000097"],
                "all_branches": False,
                "branch_ids": [branches["BLR-001"]["id"]],
                "initial_branch_id": branches["BLR-001"]["id"],
                "initial_quantity": "25",
            },
        )
        create_response.raise_for_status()
        opening_product = create_response.json()

    inventory_response = await admin.get(
        "/inventory",
        params={"branch_id": branches["BLR-001"]["id"], "limit": 100},
    )
    inventory_response.raise_for_status()
    opening_balance = next(
        item
        for item in inventory_response.json()["items"]
        if item["product_id"] == opening_product["id"]
    )
    if float(opening_balance["on_hand"]) != 25:
        raise RuntimeError("Product opening inventory was not created correctly.")

    shared_product = next(item for item in products if item["sku"] == "PHN-SG-S25")
    before_response = await admin.get(
        "/inventory",
        params={"branch_id": branches["HYD-001"]["id"], "limit": 100},
    )
    before_response.raise_for_status()
    before_quantity = sum(
        float(item["on_hand"])
        for item in before_response.json()["items"]
        if item["product_id"] == shared_product["id"]
    )

    manager = await login(
        MANAGERS["HYD-001"]["email"],
        required_password(MANAGERS["HYD-001"]["password_env"]),
    )
    request_response = await manager.post(
        "/inventory/product-requests",
        headers=csrf_headers(manager),
        json={
            "branch_id": branches["HYD-001"]["id"],
            "product_id": shared_product["id"],
            "product_name": shared_product["name"],
            "sku": shared_product["sku"],
            "quantity": "10",
            "priority": "high",
            "reason": "Verified partial-supply workflow for branch demand",
        },
    )
    request_response.raise_for_status()
    product_request = request_response.json()
    await logout(manager)

    approval_response = await admin.patch(
        f"/inventory/product-requests/{product_request['id']}",
        headers=csrf_headers(admin),
        json={
            "status": "approved",
            "product_id": shared_product["id"],
            "approved_quantity": "6",
            "admin_note": "Admin supplied available stock below the requested quantity.",
        },
    )
    approval_response.raise_for_status()
    approval = approval_response.json()
    if float(approval["quantity"]) != 10 or float(approval["approved_quantity"]) != 6:
        raise RuntimeError("Requested and approved quantities were not stored correctly.")

    after_response = await admin.get(
        "/inventory",
        params={"branch_id": branches["HYD-001"]["id"], "limit": 100},
    )
    after_response.raise_for_status()
    after_quantity = sum(
        float(item["on_hand"])
        for item in after_response.json()["items"]
        if item["product_id"] == shared_product["id"]
    )
    if after_quantity - before_quantity != 6:
        raise RuntimeError("Partial approval did not add exactly six units.")
    await logout(admin)
    print(
        "Stock workflow passed: product opening quantity 25; "
        "manager requested 10; admin supplied 6."
    )


async def main() -> None:
    await verify_all_credentials()
    await exercise_stock_workflow()


if __name__ == "__main__":
    os.environ.setdefault("STOCKHUB_ENVIRONMENT", "development")
    asyncio.run(main())
