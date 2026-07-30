import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.database import get_db
from stockhub.core.errors import AppError
from stockhub.modules.identity.dependencies import Principal, require_permission
from stockhub.modules.warehouse.models import Location, Warehouse
from stockhub.modules.warehouse.schemas import LocationResponse, WarehouseResponse

router = APIRouter(prefix="/warehouses", tags=["Warehouses"])


@router.get("", response_model=list[WarehouseResponse])
async def list_warehouses(
    branch_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("inventory.read"))],
) -> list[WarehouseResponse]:
    if not principal.can_access_branch(branch_id):
        raise AppError(
            code="BRANCH_ACCESS_DENIED", message="Branch access denied.", status_code=403
        )
    warehouses = list(
        (
            await db.scalars(
                select(Warehouse).where(
                    Warehouse.tenant_id == principal.tenant_id,
                    Warehouse.branch_id == branch_id,
                    Warehouse.is_active.is_(True),
                    Warehouse.deleted_at.is_(None),
                )
            )
        ).all()
    )
    warehouse_ids = [item.id for item in warehouses]
    locations = (
        list(
            (
                await db.scalars(
                    select(Location).where(
                        Location.tenant_id == principal.tenant_id,
                        Location.warehouse_id.in_(warehouse_ids),
                        Location.is_active.is_(True),
                        Location.deleted_at.is_(None),
                    )
                )
            ).all()
        )
        if warehouse_ids
        else []
    )
    by_warehouse: dict[uuid.UUID, list[LocationResponse]] = {}
    for location in locations:
        by_warehouse.setdefault(location.warehouse_id, []).append(
            LocationResponse(
                id=location.id,
                warehouse_id=location.warehouse_id,
                code=location.code,
                name=location.name,
                location_type=location.location_type,
            )
        )
    return [
        WarehouseResponse(
            id=item.id,
            branch_id=item.branch_id,
            code=item.code,
            name=item.name,
            is_default=item.is_default,
            locations=by_warehouse.get(item.id, []),
        )
        for item in warehouses
    ]
