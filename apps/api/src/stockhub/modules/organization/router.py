from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.database import get_db
from stockhub.modules.identity.dependencies import Principal, get_current_principal
from stockhub.modules.organization.models import Branch
from stockhub.modules.organization.schemas import BranchResponse

router = APIRouter(prefix="/branches", tags=["Branches"])


@router.get("", response_model=list[BranchResponse])
async def list_branches(
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(get_current_principal)],
) -> list[BranchResponse]:
    statement = select(Branch).where(
        Branch.tenant_id == principal.tenant_id,
        Branch.status == "active",
        Branch.deleted_at.is_(None),
    )
    if not principal.scope_all_branches:
        statement = statement.where(Branch.id.in_(principal.branch_ids))
    branches = (await db.scalars(statement.order_by(Branch.name))).all()
    return [
        BranchResponse(
            id=item.id,
            code=item.code,
            name=item.name,
            timezone=item.timezone,
            status=item.status,
        )
        for item in branches
    ]
