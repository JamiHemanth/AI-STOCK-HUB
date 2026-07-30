"""Create invoices and payment records for completed sales that predate billing."""

import asyncio
import uuid

from sqlalchemy import select
from stockhub.core.database import SessionFactory
from stockhub.modules.billing.models import Invoice
from stockhub.modules.billing.service import ensure_invoice_for_sale
from stockhub.modules.identity.dependencies import PermissionScope, Principal
from stockhub.modules.sales.models import Sale


async def backfill() -> None:
    created = 0
    async with SessionFactory() as db:
        sales = (
            await db.scalars(
                select(Sale)
                .outerjoin(
                    Invoice,
                    (Invoice.sale_id == Sale.id) & (Invoice.tenant_id == Sale.tenant_id),
                )
                .where(
                    Sale.status.in_(("completed", "partially_returned", "returned")),
                    Invoice.id.is_(None),
                )
                .order_by(Sale.completed_at, Sale.id)
            )
        ).all()
        for sale in sales:
            assignment_id = uuid.uuid4()
            principal = Principal(
                user_id=sale.created_by,
                tenant_id=sale.tenant_id,
                session_id=uuid.uuid4(),
                display_name="Billing migration",
                email="billing-migration@localhost",
                permissions=frozenset({"branches.all"}),
                branch_ids=frozenset(),
                permission_scopes=(
                    PermissionScope(
                        assignment_id=assignment_id,
                        role_id=uuid.uuid4(),
                        branch_id=None,
                        permissions=frozenset({"branches.all"}),
                    ),
                ),
                csrf_hash="",
                scope_all_branches=True,
            )
            await ensure_invoice_for_sale(db, principal=principal, sale=sale)
            created += 1
        await db.commit()
    print(f"Billing backfill complete: {created} invoice(s) created.")


if __name__ == "__main__":
    asyncio.run(backfill())
