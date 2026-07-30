"""Replace local demo accounts and operational catalog data with the requested set."""

import asyncio
import os
import secrets
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from seed import CATEGORIES, PRODUCTS
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from stockhub.core.config import get_settings
from stockhub.core.database import SessionFactory
from stockhub.core.security import hash_password, password_hasher
from stockhub.modules.access.models import AccessAssignment, Role, UserRole
from stockhub.modules.catalog.models import Category, Product, ProductIdentifier
from stockhub.modules.identity.models import User, UserBranch
from stockhub.modules.inventory.models import InventoryBalance, StockMovement
from stockhub.modules.organization.models import Branch, Tenant
from stockhub.modules.warehouse.models import Location, Warehouse
from stockhub.modules.workforce.models import EmployeeProfile, SalesTarget

ADMIN = {
    "name": "Silla Charan",
    "email": "sillacharan@gmail.com",
    "password_env": "STOCKHUB_RESET_ADMIN_PASSWORD",
}

MANAGERS = {
    "BLR-001": {
        "name": "Jami Hemanth",
        "email": "jamihemanth@gmail.com",
        "password_env": "STOCKHUB_RESET_BLR_MANAGER_PASSWORD",
    },
    "HYD-001": {
        "name": "Syam Dumpala",
        "email": "syamdumpala@gmail.com",
        "password_env": "STOCKHUB_RESET_HYD_MANAGER_PASSWORD",
    },
    "MAA-001": {
        "name": "Kowshik",
        "email": "kowshik@gmail.com",
        "password_env": "STOCKHUB_RESET_MAA_MANAGER_PASSWORD",
    },
}

EMPLOYEES = {
    "BLR-001": (
        "Aarav Sharma",
        "Diya Rao",
        "Rohan Mehta",
        "Kavya Nair",
        "Arjun Patel",
        "Sneha Iyer",
        "Rahul Verma",
        "Ananya Das",
        "Kiran Kumar",
        "Meera Joshi",
    ),
    "HYD-001": (
        "Vikram Reddy",
        "Priya Iyer",
        "Sai Kiran",
        "Nisha Rao",
        "Aditya Varma",
        "Pooja Naik",
        "Rohit Kumar",
        "Lakshmi Devi",
        "Naveen Babu",
        "Keerthi Reddy",
    ),
    "MAA-001": (
        "Nikhil Kumar",
        "Divya Menon",
        "Karthik Raj",
        "Harini Selvam",
        "Surya Prakash",
        "Aishwarya Raman",
        "Vignesh Kumar",
        "Janani Devi",
        "Pranav Subramani",
        "Swetha Mohan",
    ),
}

BRANCH_EMAIL_LABELS = {
    "BLR-001": "blr",
    "HYD-001": "hyd",
    "MAA-001": "maa",
}


def required_password(environment_name: str) -> str:
    value = os.environ.get(environment_name)
    if not value:
        raise RuntimeError(f"Missing required environment value: {environment_name}")
    return value


def hash_requested_password(value: str) -> str:
    """Hash exact user-supplied demo credentials without changing the app policy."""
    return hash_password(value) if len(value) >= 12 else password_hasher.hash(value)


def add_role_scope(
    *,
    db: AsyncSession,
    tenant_id: uuid.UUID,
    user: User,
    role: Role,
    branch: Branch | None,
    manager: User | None,
    assigned_by: User,
) -> None:
    db.add(
        UserRole(
            tenant_id=tenant_id,
            user_id=user.id,
            role_id=role.id,
            branch_id=branch.id if branch else None,
        )
    )
    db.add(
        AccessAssignment(
            tenant_id=tenant_id,
            user_id=user.id,
            role_id=role.id,
            branch_id=branch.id if branch else None,
            manager_user_id=manager.id if manager else None,
            is_primary=True,
            status="active",
            valid_from=datetime.now(UTC),
            valid_until=None,
            assigned_by=assigned_by.id,
        )
    )
    if branch is not None:
        db.add(UserBranch(tenant_id=tenant_id, user_id=user.id, branch_id=branch.id))


async def reseed() -> None:
    settings = get_settings()
    if settings.environment == "production":
        raise RuntimeError("This controlled reset is disabled in production.")

    async with SessionFactory() as db:
        tenant = await db.scalar(select(Tenant).where(Tenant.slug == "stockhub"))
        if tenant is None:
            raise RuntimeError("Tenant 'stockhub' does not exist.")
        branches = {
            branch.code: branch
            for branch in (
                await db.scalars(
                    select(Branch)
                    .where(
                        Branch.tenant_id == tenant.id,
                        Branch.status == "active",
                        Branch.deleted_at.is_(None),
                    )
                    .order_by(Branch.code)
                )
            ).all()
        }
        missing_branches = set(MANAGERS) - set(branches)
        if missing_branches:
            raise RuntimeError(f"Missing branches: {sorted(missing_branches)}")
        roles = {
            role.code: role
            for role in (
                await db.scalars(
                    select(Role).where(
                        Role.tenant_id == tenant.id,
                        Role.deleted_at.is_(None),
                    )
                )
            ).all()
        }
        for role_code in ("super_admin", "branch_manager", "employee"):
            if role_code not in roles:
                raise RuntimeError(f"Missing role: {role_code}")
        location_rows = (
            await db.execute(
                select(Branch.code, Location)
                .join(Warehouse, Warehouse.branch_id == Branch.id)
                .join(Location, Location.warehouse_id == Warehouse.id)
                .where(
                    Branch.tenant_id == tenant.id,
                    Warehouse.is_default.is_(True),
                    Warehouse.is_active.is_(True),
                    Warehouse.deleted_at.is_(None),
                    Location.is_active.is_(True),
                    Location.deleted_at.is_(None),
                )
                .order_by(Branch.code, Location.created_at)
            )
        ).all()
        locations: dict[str, Location] = {}
        for branch_code, location in location_rows:
            locations.setdefault(branch_code, location)
        if set(MANAGERS) - set(locations):
            raise RuntimeError("Every requested branch must have an active default location.")

        await db.execute(
            text(
                "TRUNCATE TABLE identity_users, catalog_categories, "
                "platform_outbox_events RESTART IDENTITY CASCADE"
            )
        )

        now = datetime.now(UTC)
        admin = User(
            tenant_id=tenant.id,
            email=ADMIN["email"],
            display_name=ADMIN["name"],
            password_hash=hash_requested_password(
                required_password(ADMIN["password_env"])
            ),
            employee_code_hash=hash_password(secrets.token_urlsafe(24)),
            status="active",
            email_verified_at=now,
        )
        db.add(admin)
        await db.flush()
        add_role_scope(
            db=db,
            tenant_id=tenant.id,
            user=admin,
            role=roles["super_admin"],
            branch=None,
            manager=None,
            assigned_by=admin,
        )
        for branch in branches.values():
            db.add(UserBranch(tenant_id=tenant.id, user_id=admin.id, branch_id=branch.id))

        managers: dict[str, User] = {}
        for manager_number, branch_code in enumerate(MANAGERS, start=1):
            branch = branches[branch_code]
            manager_seed = MANAGERS[branch_code]
            manager = User(
                tenant_id=tenant.id,
                email=manager_seed["email"],
                display_name=manager_seed["name"],
                password_hash=hash_requested_password(
                    required_password(manager_seed["password_env"])
                ),
                employee_code_hash=hash_password(secrets.token_urlsafe(24)),
                status="active",
                email_verified_at=now,
            )
            db.add(manager)
            await db.flush()
            add_role_scope(
                db=db,
                tenant_id=tenant.id,
                user=manager,
                role=roles["branch_manager"],
                branch=branch,
                manager=admin,
                assigned_by=admin,
            )
            db.add(
                EmployeeProfile(
                    tenant_id=tenant.id,
                    user_id=manager.id,
                    branch_id=branch.id,
                    employee_number=f"MGR-{manager_number:03d}",
                    job_title="Branch Manager",
                    hired_on=date(2025, 7, 1),
                    annual_salary=Decimal("900000"),
                    created_by=admin.id,
                )
            )
            db.add(
                SalesTarget(
                    tenant_id=tenant.id,
                    user_id=manager.id,
                    branch_id=branch.id,
                    period_start=date(2026, 7, 1),
                    period_end=date(2026, 7, 31),
                    revenue_target=Decimal("3000000"),
                    units_target=Decimal("120"),
                    transactions_target=60,
                    created_by=admin.id,
                )
            )
            managers[branch_code] = manager

        employee_count = 0
        for branch_code, employee_names in EMPLOYEES.items():
            branch = branches[branch_code]
            manager = managers[branch_code]
            email_label = BRANCH_EMAIL_LABELS[branch_code]
            for employee_index, employee_name in enumerate(employee_names, start=1):
                first_name = employee_name.split()[0]
                employee = User(
                    tenant_id=tenant.id,
                    email=(
                        f"{first_name.lower()}.{email_label}{employee_index:02d}"
                        "@stockhub.example.com"
                    ),
                    display_name=employee_name,
                    password_hash=hash_requested_password(f"{first_name}@2006"),
                    employee_code_hash=hash_password(secrets.token_urlsafe(24)),
                    status="active",
                    email_verified_at=now,
                )
                db.add(employee)
                await db.flush()
                add_role_scope(
                    db=db,
                    tenant_id=tenant.id,
                    user=employee,
                    role=roles["employee"],
                    branch=branch,
                    manager=manager,
                    assigned_by=manager,
                )
                db.add(
                    EmployeeProfile(
                        tenant_id=tenant.id,
                        user_id=employee.id,
                        branch_id=branch.id,
                        employee_number=(
                            f"{branch_code.split('-')[0]}-E{employee_index:03d}"
                        ),
                        job_title=(
                            "Senior Electronics Sales Associate"
                            if employee_index <= 2
                            else "Electronics Sales Associate"
                        ),
                        hired_on=date(2026, 1, 15),
                        annual_salary=Decimal("420000"),
                        created_by=manager.id,
                    )
                )
                db.add(
                    SalesTarget(
                        tenant_id=tenant.id,
                        user_id=employee.id,
                        branch_id=branch.id,
                        period_start=date(2026, 7, 1),
                        period_end=date(2026, 7, 31),
                        revenue_target=Decimal("350000"),
                        units_target=Decimal("20"),
                        transactions_target=12,
                        created_by=manager.id,
                    )
                )
                employee_count += 1

        categories = {
            seed.code: Category(
                tenant_id=tenant.id,
                parent_id=None,
                code=seed.code,
                name=seed.name,
            )
            for seed in CATEGORIES
        }
        db.add_all(categories.values())
        await db.flush()

        products: list[Product] = []
        for product_seed in PRODUCTS:
            margin = (
                (product_seed.selling_price - product_seed.unit_cost)
                / product_seed.unit_cost
                * Decimal("100")
            ).quantize(Decimal("0.0001"))
            product = Product(
                tenant_id=tenant.id,
                category_id=categories[product_seed.category_code].id,
                sku=product_seed.sku,
                name=product_seed.name,
                description=product_seed.description,
                unit="each",
                selling_price=product_seed.selling_price,
                cost_price=product_seed.unit_cost,
                margin_percent=margin,
                tax_rate=Decimal("18"),
                is_active=True,
            )
            db.add(product)
            await db.flush()
            db.add(
                ProductIdentifier(
                    tenant_id=tenant.id,
                    product_id=product.id,
                    kind="barcode",
                    value=product_seed.barcode,
                )
            )
            products.append(product)

        ordered_branch_codes = ("BLR-001", "HYD-001", "MAA-001")
        for branch_index, branch_code in enumerate(ordered_branch_codes):
            branch = branches[branch_code]
            location = locations[branch_code]
            for product, product_seed in zip(products, PRODUCTS, strict=True):
                quantity = Decimal(product_seed.opening_stock[branch_index])
                balance = InventoryBalance(
                    tenant_id=tenant.id,
                    branch_id=branch.id,
                    location_id=location.id,
                    product_id=product.id,
                    lot_key="",
                    condition="available",
                    on_hand=quantity,
                    reserved=Decimal("0"),
                    average_cost=product.cost_price,
                )
                db.add(balance)
                db.add(
                    StockMovement(
                        tenant_id=tenant.id,
                        branch_id=branch.id,
                        product_id=product.id,
                        source_location_id=None,
                        destination_location_id=location.id,
                        movement_type="opening_balance",
                        quantity=quantity,
                        unit_cost=product.cost_price,
                        lot_key="",
                        source_condition=None,
                        destination_condition="available",
                        reason="Controlled opening inventory reset",
                        source_document_type="seed",
                        source_document_id=None,
                        actor_id=admin.id,
                        idempotency_key=f"reset:{branch_code}:{product.sku}",
                        correlation_id="controlled-account-reset",
                        occurred_at=now,
                    )
                )

        await db.commit()
        print(
            "Reset completed: "
            f"1 admin, {len(managers)} managers, {employee_count} employees, "
            f"{len(products)} products, {len(products) * len(branches)} inventory balances."
        )


if __name__ == "__main__":
    asyncio.run(reseed())
