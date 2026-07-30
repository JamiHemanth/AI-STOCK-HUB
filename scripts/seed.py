import asyncio
import os
import secrets
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from stockhub.core.config import get_settings
from stockhub.core.database import SessionFactory
from stockhub.core.security import hash_password
from stockhub.modules.access.models import (
    AccessAssignment,
    Permission,
    Role,
    RolePermission,
    UserRole,
)
from stockhub.modules.catalog.models import Category, Product, ProductIdentifier
from stockhub.modules.identity.models import User, UserBranch
from stockhub.modules.inventory.models import InventoryBalance, StockMovement
from stockhub.modules.organization.models import Branch, Tenant
from stockhub.modules.sales.models import Sale, SaleLine
from stockhub.modules.warehouse.models import Location, Warehouse
from stockhub.modules.workforce.models import EmployeeProfile, SalesTarget

PERMISSIONS = {
    "branches.all": "View and operate all branches in the tenant.",
    "catalog.write": "Create and change company catalog records.",
    "inventory.read": "View authorized branch inventory.",
    "inventory.adjust": "Approve requested stock and make controlled stock-out corrections.",
    "purchase.approve": "Approve purchases within policy.",
    "transfer.approve": "Approve transfers within policy.",
    "reports.executive": "View company executive reporting.",
    "reports.company": "View company-wide branch sales and billing reports.",
    "audit.read": "View authorized audit evidence.",
    "employees.manage": "Create and manage employee accounts in authorized branches.",
    "employees.read": "View employees in authorized branches.",
    "targets.manage": "Create and change sales targets for authorized employees.",
    "performance.read": "View employee performance in authorized branches.",
    "performance.self": "View the signed-in employee's own performance.",
    "sales.create": "Create customer sales in authorized branches.",
    "sales.complete": "Complete and receive payment for customer sales.",
    "receipts.read": "View authorized completed-sale receipts.",
}

MANAGER_PERMISSIONS = {
    "inventory.read",
    "purchase.approve",
    "transfer.approve",
    "employees.manage",
    "employees.read",
    "targets.manage",
    "performance.read",
    "sales.create",
    "sales.complete",
    "receipts.read",
}

EMPLOYEE_PERMISSIONS = {
    "inventory.read",
    "performance.self",
    "sales.create",
    "sales.complete",
    "receipts.read",
}


@dataclass(frozen=True, slots=True)
class BranchSeed:
    code: str
    name: str
    address: str
    manager_name: str
    manager_email: str


@dataclass(frozen=True, slots=True)
class CategorySeed:
    code: str
    name: str


@dataclass(frozen=True, slots=True)
class ProductSeed:
    category_code: str
    sku: str
    name: str
    description: str
    barcode: str
    selling_price: Decimal
    unit_cost: Decimal
    opening_stock: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class EmployeeSeed:
    branch_index: int
    employee_number: str
    name: str
    email: str
    job_title: str
    sales_count: int
    revenue_target: Decimal


BRANCHES = (
    BranchSeed(
        code="BLR-001",
        name="Bengaluru Central Electronics",
        address="MG Road, Bengaluru, Karnataka",
        manager_name="Ananya Rao",
        manager_email="ananya.rao@stockhub.example.com",
    ),
    BranchSeed(
        code="HYD-001",
        name="Hyderabad Hitech Electronics",
        address="Hitech City, Hyderabad, Telangana",
        manager_name="Arjun Reddy",
        manager_email="arjun.reddy@stockhub.example.com",
    ),
    BranchSeed(
        code="MAA-001",
        name="Chennai T Nagar Electronics",
        address="T Nagar, Chennai, Tamil Nadu",
        manager_name="Meera Krishnan",
        manager_email="meera.krishnan@stockhub.example.com",
    ),
)

CATEGORIES = (
    CategorySeed(code="SMARTPHONES", name="Smartphones"),
    CategorySeed(code="COMPUTERS", name="Computers and Laptops"),
    CategorySeed(code="HOME-ENT", name="Home Entertainment"),
    CategorySeed(code="ACCESSORIES", name="Electronics Accessories"),
)

PRODUCTS = (
    ProductSeed(
        category_code="SMARTPHONES",
        sku="PHN-SG-S25",
        name="Galaxy S25 5G Smartphone",
        description="Premium 5G smartphone, 256 GB storage.",
        barcode="8901000000011",
        selling_price=Decimal("74999.00"),
        unit_cost=Decimal("61500.00"),
        opening_stock=(24, 18, 16),
    ),
    ProductSeed(
        category_code="SMARTPHONES",
        sku="PHN-AP-IP16",
        name="iPhone 16 Smartphone",
        description="Flagship smartphone, 128 GB storage.",
        barcode="8901000000028",
        selling_price=Decimal("79900.00"),
        unit_cost=Decimal("68000.00"),
        opening_stock=(20, 15, 14),
    ),
    ProductSeed(
        category_code="SMARTPHONES",
        sku="PHN-OP-13R",
        name="OnePlus 13R 5G Smartphone",
        description="Performance-focused 5G smartphone, 256 GB storage.",
        barcode="8901000000035",
        selling_price=Decimal("42999.00"),
        unit_cost=Decimal("35000.00"),
        opening_stock=(28, 22, 20),
    ),
    ProductSeed(
        category_code="COMPUTERS",
        sku="LTP-DL-IN14",
        name="Dell Inspiron 14 Laptop",
        description="14-inch productivity laptop with 16 GB RAM and 512 GB SSD.",
        barcode="8901000000042",
        selling_price=Decimal("62990.00"),
        unit_cost=Decimal("51000.00"),
        opening_stock=(12, 10, 8),
    ),
    ProductSeed(
        category_code="COMPUTERS",
        sku="LTP-LN-SLIM5",
        name="Lenovo IdeaPad Slim 5 Laptop",
        description="Portable 14-inch laptop with 16 GB RAM and 1 TB SSD.",
        barcode="8901000000059",
        selling_price=Decimal("69990.00"),
        unit_cost=Decimal("57500.00"),
        opening_stock=(10, 9, 7),
    ),
    ProductSeed(
        category_code="HOME-ENT",
        sku="TV-SN-55UHD",
        name="Sony 55-inch 4K Smart TV",
        description="Ultra-HD smart television with HDR support.",
        barcode="8901000000066",
        selling_price=Decimal("74990.00"),
        unit_cost=Decimal("61000.00"),
        opening_stock=(8, 7, 6),
    ),
    ProductSeed(
        category_code="ACCESSORIES",
        sku="AUD-JB-FLIP",
        name="JBL Portable Bluetooth Speaker",
        description="Water-resistant portable wireless speaker.",
        barcode="8901000000073",
        selling_price=Decimal("14999.00"),
        unit_cost=Decimal("10500.00"),
        opening_stock=(32, 26, 24),
    ),
    ProductSeed(
        category_code="ACCESSORIES",
        sku="ACC-LG-MX3S",
        name="Logitech Wireless Productivity Mouse",
        description="Ergonomic multi-device wireless mouse.",
        barcode="8901000000080",
        selling_price=Decimal("9995.00"),
        unit_cost=Decimal("7000.00"),
        opening_stock=(36, 30, 28),
    ),
)

EMPLOYEES = (
    EmployeeSeed(
        0,
        "BLR-E101",
        "Rohan Mehta",
        "rohan.mehta@stockhub.example.com",
        "Senior Electronics Sales Associate",
        7,
        Decimal("390000"),
    ),
    EmployeeSeed(
        0,
        "BLR-E102",
        "Kavya Nair",
        "kavya.nair@stockhub.example.com",
        "Electronics Sales Associate",
        5,
        Decimal("330000"),
    ),
    EmployeeSeed(
        1,
        "HYD-E201",
        "Vikram Shah",
        "vikram.shah@stockhub.example.com",
        "Senior Electronics Sales Associate",
        8,
        Decimal("430000"),
    ),
    EmployeeSeed(
        1,
        "HYD-E202",
        "Priya Iyer",
        "priya.iyer@stockhub.example.com",
        "Electronics Sales Associate",
        4,
        Decimal("300000"),
    ),
    EmployeeSeed(
        2,
        "MAA-E301",
        "Nikhil Kumar",
        "nikhil.kumar@stockhub.example.com",
        "Electronics Sales Associate",
        6,
        Decimal("350000"),
    ),
    EmployeeSeed(
        2,
        "MAA-E302",
        "Divya Menon",
        "divya.menon@stockhub.example.com",
        "Customer Experience & Sales Associate",
        5,
        Decimal("320000"),
    ),
)


async def seed() -> None:
    settings = get_settings()
    if settings.environment == "production":
        raise RuntimeError("the development seed cannot run in production")
    password = os.environ.get("STOCKHUB_SEED_ADMIN_PASSWORD")
    employee_code = os.environ.get("STOCKHUB_SEED_EMPLOYEE_CODE")
    manager_password = os.environ.get("STOCKHUB_SEED_MANAGER_PASSWORD")
    employee_password = os.environ.get("STOCKHUB_SEED_EMPLOYEE_PASSWORD")
    if not password or not employee_code or not manager_password or not employee_password:
        raise RuntimeError(
            "set STOCKHUB_SEED_ADMIN_PASSWORD, STOCKHUB_SEED_EMPLOYEE_CODE, "
            "STOCKHUB_SEED_MANAGER_PASSWORD, and STOCKHUB_SEED_EMPLOYEE_PASSWORD "
            "before seeding"
        )
    async with SessionFactory() as db:
        existing = await db.scalar(select(Tenant.id).where(Tenant.slug == "stockhub"))
        if existing is not None:
            print("Seed skipped: tenant 'stockhub' already exists.")
            return

        tenant = Tenant(
            slug="stockhub",
            name="StockHub Electronics India",
            country_code="IN",
            base_currency="INR",
        )
        db.add(tenant)
        await db.flush()

        branches: list[Branch] = []
        locations: list[Location] = []
        for branch_seed in BRANCHES:
            branch = Branch(
                tenant_id=tenant.id,
                code=branch_seed.code,
                name=branch_seed.name,
                timezone="Asia/Kolkata",
                address=branch_seed.address,
            )
            db.add(branch)
            await db.flush()
            warehouse = Warehouse(
                tenant_id=tenant.id,
                branch_id=branch.id,
                code="MAIN",
                name=f"{branch_seed.name} Main Warehouse",
                is_default=True,
            )
            db.add(warehouse)
            await db.flush()
            location = Location(
                tenant_id=tenant.id,
                warehouse_id=warehouse.id,
                code="AVAILABLE",
                name="Available Stock",
                location_type="storage",
            )
            db.add(location)
            await db.flush()
            branches.append(branch)
            locations.append(location)

        permission_models = [
            Permission(code=code, description=description)
            for code, description in PERMISSIONS.items()
        ]
        db.add_all(permission_models)
        admin_role = Role(tenant_id=tenant.id, code="super_admin", name="Super Admin")
        manager_role = Role(
            tenant_id=tenant.id,
            code="branch_manager",
            name="Branch Manager",
            description="Manages catalog and inventory for an assigned electronics branch.",
        )
        employee_role = Role(
            tenant_id=tenant.id,
            code="employee",
            name="Branch Employee",
            description="Records branch inventory and sales and views personal performance.",
        )
        db.add_all([admin_role, manager_role, employee_role])
        await db.flush()
        for permission in permission_models:
            db.add(RolePermission(role_id=admin_role.id, permission_id=permission.id))
            if permission.code in MANAGER_PERMISSIONS:
                db.add(RolePermission(role_id=manager_role.id, permission_id=permission.id))
            if permission.code in EMPLOYEE_PERMISSIONS:
                db.add(RolePermission(role_id=employee_role.id, permission_id=permission.id))

        admin = User(
            tenant_id=tenant.id,
            email=os.environ.get("STOCKHUB_SEED_ADMIN_EMAIL", "admin@stockhub.example.com").lower(),
            display_name="StockHub Electronics Administrator",
            password_hash=hash_password(password),
            employee_code_hash=hash_password(employee_code),
            status="active",
            email_verified_at=datetime.now(UTC),
        )
        db.add(admin)
        await db.flush()
        db.add(
            UserRole(
                tenant_id=tenant.id,
                user_id=admin.id,
                role_id=admin_role.id,
                branch_id=None,
            )
        )
        db.add(
            AccessAssignment(
                tenant_id=tenant.id,
                user_id=admin.id,
                role_id=admin_role.id,
                branch_id=None,
                manager_user_id=None,
                is_primary=True,
                status="active",
                valid_from=datetime.now(UTC),
                valid_until=None,
                assigned_by=admin.id,
            )
        )
        for branch in branches:
            db.add(UserBranch(tenant_id=tenant.id, user_id=admin.id, branch_id=branch.id))

        managers: list[User] = []
        for manager_index, (manager_seed, branch) in enumerate(
            zip(BRANCHES, branches, strict=True), start=1
        ):
            manager = User(
                tenant_id=tenant.id,
                email=manager_seed.manager_email,
                display_name=manager_seed.manager_name,
                password_hash=hash_password(manager_password),
                employee_code_hash=hash_password(secrets.token_urlsafe(24)),
                status="active",
                email_verified_at=datetime.now(UTC),
            )
            db.add(manager)
            await db.flush()
            db.add(UserBranch(tenant_id=tenant.id, user_id=manager.id, branch_id=branch.id))
            db.add(
                UserRole(
                    tenant_id=tenant.id,
                    user_id=manager.id,
                    role_id=manager_role.id,
                    branch_id=branch.id,
                )
            )
            db.add(
                AccessAssignment(
                    tenant_id=tenant.id,
                    user_id=manager.id,
                    role_id=manager_role.id,
                    branch_id=branch.id,
                    manager_user_id=admin.id,
                    is_primary=True,
                    status="active",
                    valid_from=datetime.now(UTC),
                    valid_until=None,
                    assigned_by=admin.id,
                )
            )
            db.add(
                EmployeeProfile(
                    tenant_id=tenant.id,
                    user_id=manager.id,
                    branch_id=branch.id,
                    employee_number=f"MGR-{manager_index:03d}",
                    job_title="Branch Manager",
                    hired_on=date.today() - timedelta(days=365),
                    annual_salary=Decimal("0"),
                    created_by=admin.id,
                )
            )
            managers.append(manager)

        categories = {
            category_seed.code: Category(
                tenant_id=tenant.id,
                parent_id=None,
                code=category_seed.code,
                name=category_seed.name,
            )
            for category_seed in CATEGORIES
        }
        db.add_all(categories.values())
        await db.flush()

        products: list[Product] = []
        for product_seed in PRODUCTS:
            product = Product(
                tenant_id=tenant.id,
                category_id=categories[product_seed.category_code].id,
                sku=product_seed.sku,
                name=product_seed.name,
                description=product_seed.description,
                unit="each",
                selling_price=product_seed.selling_price,
                tax_rate=Decimal("18.00"),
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

        now = datetime.now(UTC)
        balances: dict[tuple[int, int], InventoryBalance] = {}
        for branch_index, (branch, location) in enumerate(zip(branches, locations, strict=True)):
            for product_index, (product, product_seed) in enumerate(
                zip(products, PRODUCTS, strict=True)
            ):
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
                    average_cost=product_seed.unit_cost,
                )
                db.add(balance)
                balances[(branch_index, product_index)] = balance
                db.add(
                    StockMovement(
                        tenant_id=tenant.id,
                        branch_id=branch.id,
                        product_id=product.id,
                        source_location_id=None,
                        destination_location_id=location.id,
                        movement_type="opening_balance",
                        quantity=quantity,
                        unit_cost=product_seed.unit_cost,
                        lot_key="",
                        source_condition=None,
                        destination_condition="available",
                        reason="Secured development seed opening stock",
                        source_document_type="development_seed",
                        source_document_id=None,
                        actor_id=admin.id,
                        idempotency_key=f"seed-opening-{branch.code}-{product.sku}",
                        correlation_id="development-seed-electronics",
                        occurred_at=now,
                    )
                )

        await db.flush()
        period_start = date(now.year, now.month, 1)
        next_month = (
            date(now.year + 1, 1, 1) if now.month == 12 else date(now.year, now.month + 1, 1)
        )
        period_end = next_month - timedelta(days=1)
        employees: list[User] = []
        for employee_index, employee_seed in enumerate(EMPLOYEES):
            branch = branches[employee_seed.branch_index]
            manager = managers[employee_seed.branch_index]
            employee = User(
                tenant_id=tenant.id,
                email=employee_seed.email,
                display_name=employee_seed.name,
                password_hash=hash_password(employee_password),
                employee_code_hash=hash_password(employee_code),
                status="active",
                email_verified_at=now,
            )
            db.add(employee)
            await db.flush()
            db.add_all(
                [
                    UserBranch(tenant_id=tenant.id, user_id=employee.id, branch_id=branch.id),
                    UserRole(
                        tenant_id=tenant.id,
                        user_id=employee.id,
                        role_id=employee_role.id,
                        branch_id=branch.id,
                    ),
                    AccessAssignment(
                        tenant_id=tenant.id,
                        user_id=employee.id,
                        role_id=employee_role.id,
                        branch_id=branch.id,
                        manager_user_id=manager.id,
                        is_primary=True,
                        status="active",
                        valid_from=now,
                        valid_until=None,
                        assigned_by=manager.id,
                    ),
                    EmployeeProfile(
                        tenant_id=tenant.id,
                        user_id=employee.id,
                        branch_id=branch.id,
                        employee_number=employee_seed.employee_number,
                        job_title=employee_seed.job_title,
                        hired_on=period_start - timedelta(days=90 + employee_index * 17),
                        created_by=manager.id,
                    ),
                    SalesTarget(
                        tenant_id=tenant.id,
                        user_id=employee.id,
                        branch_id=branch.id,
                        period_start=period_start,
                        period_end=period_end,
                        revenue_target=employee_seed.revenue_target,
                        units_target=Decimal(employee_seed.sales_count + 2),
                        transactions_target=employee_seed.sales_count,
                        created_by=manager.id,
                    ),
                ]
            )
            employees.append(employee)

        await db.flush()
        for employee_index, (employee, employee_seed) in enumerate(
            zip(employees, EMPLOYEES, strict=True)
        ):
            branch_index = employee_seed.branch_index
            for sale_index in range(employee_seed.sales_count):
                product_index = (employee_index * 2 + sale_index) % len(products)
                product = products[product_index]
                product_seed = PRODUCTS[product_index]
                branch = branches[branch_index]
                location = locations[branch_index]
                balance = balances[(branch_index, product_index)]
                quantity = Decimal("1")
                subtotal = product.selling_price * quantity
                tax = (subtotal * product.tax_rate / Decimal("100")).quantize(Decimal("0.0001"))
                completed_at = now - timedelta(
                    days=(sale_index * 2 + employee_index) % max(now.day, 1),
                    hours=(employee_index + sale_index) % 8,
                )
                sale = Sale(
                    tenant_id=tenant.id,
                    branch_id=branch.id,
                    created_by=employee.id,
                    sale_number=(
                        f"SEED-{branch.code}-{employee_seed.employee_number}-{sale_index + 1:03d}"
                    ),
                    status="completed",
                    payment_status="paid",
                    payment_reference=f"DEMO-{employee_index + 1:02d}-{sale_index + 1:03d}",
                    currency="INR",
                    subtotal=subtotal,
                    tax_total=tax,
                    total=subtotal + tax,
                    completed_at=completed_at,
                )
                db.add(sale)
                await db.flush()
                db.add(
                    SaleLine(
                        tenant_id=tenant.id,
                        sale_id=sale.id,
                        product_id=product.id,
                        location_id=location.id,
                        line_number=1,
                        product_name=product.name,
                        sku=product.sku,
                        quantity=quantity,
                        unit_price=product.selling_price,
                        tax_rate=product.tax_rate,
                        tax_amount=tax,
                        line_total=subtotal + tax,
                        unit_cost_snapshot=product_seed.unit_cost,
                    )
                )
                balance.on_hand -= quantity
                balance.version += 1
                db.add(
                    StockMovement(
                        tenant_id=tenant.id,
                        branch_id=branch.id,
                        product_id=product.id,
                        source_location_id=location.id,
                        destination_location_id=None,
                        movement_type="sale",
                        quantity=quantity,
                        unit_cost=product_seed.unit_cost,
                        lot_key="",
                        source_condition="available",
                        destination_condition=None,
                        reason=f"Seeded sale {sale.sale_number}",
                        source_document_type="sale",
                        source_document_id=sale.id,
                        actor_id=employee.id,
                        idempotency_key=f"seed-sale-{employee.id}-{sale_index}",
                        correlation_id="development-seed-workforce",
                        occurred_at=completed_at,
                    )
                )

        await db.commit()
        print(
            f"Seeded tenant={tenant.slug} branches={len(branches)} "
            f"managers={len(BRANCHES)} employees={len(employees)} "
            f"products={len(products)} admin={admin.email}"
        )


if __name__ == "__main__":
    asyncio.run(seed())
