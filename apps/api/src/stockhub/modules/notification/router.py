import uuid
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select, update
from sqlalchemy.engine import Row
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.database import get_db
from stockhub.core.errors import AppError
from stockhub.core.security import hash_opaque_token
from stockhub.modules.identity.dependencies import Principal, require_permission
from stockhub.modules.identity.models import User
from stockhub.modules.inventory.models import ProductRequest
from stockhub.modules.inventory.schemas import ProductRequestUpdate
from stockhub.modules.inventory.service import review_product_request
from stockhub.modules.notification.models import ApprovalActionToken
from stockhub.modules.notification.schemas import ApprovalActionResponse, ApprovalDecision
from stockhub.modules.organization.models import Branch

router = APIRouter(prefix="/notifications", tags=["Notifications"])


def _require_admin(principal: Principal) -> None:
    if "branches.all" not in principal.permissions:
        raise AppError(
            code="ADMIN_REQUIRED",
            message="Only administrators can review product requests.",
            status_code=403,
        )


def _token_status(
    token: ApprovalActionToken,
    item: ProductRequest,
    now: datetime,
) -> Literal["available", "expired", "used", "revoked", "request_closed"]:
    if token.revoked_at is not None:
        return "revoked"
    if token.used_at is not None:
        return "used"
    if token.expires_at <= now:
        return "expired"
    if item.status != "requested":
        return "request_closed"
    return "available"


async def _approval_row(
    db: AsyncSession,
    *,
    raw_token: str,
    tenant_id: uuid.UUID,
    lock: bool = False,
) -> Row[Any] | None:
    statement = (
        select(
            ApprovalActionToken,
            ProductRequest,
            Branch.code,
            Branch.name,
            User.display_name,
        )
        .join(ProductRequest, ProductRequest.id == ApprovalActionToken.product_request_id)
        .join(Branch, Branch.id == ProductRequest.branch_id)
        .join(User, User.id == ProductRequest.requested_by)
        .where(
            ApprovalActionToken.token_hash == hash_opaque_token(raw_token),
            ApprovalActionToken.tenant_id == tenant_id,
            ProductRequest.tenant_id == tenant_id,
        )
    )
    if lock:
        statement = statement.with_for_update(of=(ApprovalActionToken, ProductRequest))
    return (await db.execute(statement)).one_or_none()


def _response(row: Row[Any], now: datetime) -> ApprovalActionResponse:
    token, item, branch_code, branch_name, requester_name = row
    status = _token_status(token, item, now)
    return ApprovalActionResponse(
        request_id=item.id,
        branch_id=item.branch_id,
        branch_code=branch_code,
        branch_name=branch_name,
        requester_name=requester_name,
        product_id=item.product_id,
        product_name=item.product_name,
        sku=item.sku,
        quantity=item.quantity,
        approved_quantity=item.approved_quantity,
        priority=item.priority,
        reason=item.reason,
        request_status=item.status,
        admin_note=item.admin_note,
        requested_at=item.created_at,
        token_status=status,
        expires_at=token.expires_at,
        action_available=status == "available",
    )


@router.get(
    "/approval-actions/{token}",
    response_model=ApprovalActionResponse,
)
async def get_approval_action(
    token: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("inventory.adjust"))],
) -> ApprovalActionResponse:
    _require_admin(principal)
    row = await _approval_row(
        db,
        raw_token=token,
        tenant_id=principal.tenant_id,
    )
    if row is None:
        raise AppError(
            code="APPROVAL_LINK_INVALID",
            message="This approval link is invalid or is not available to this workspace.",
            status_code=404,
        )
    return _response(row, datetime.now(UTC))


@router.post(
    "/approval-actions/{token}",
    response_model=ApprovalActionResponse,
)
async def decide_approval_action(
    token: str,
    payload: ApprovalDecision,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("inventory.adjust"))],
) -> ApprovalActionResponse:
    _require_admin(principal)
    now = datetime.now(UTC)
    row = await _approval_row(
        db,
        raw_token=token,
        tenant_id=principal.tenant_id,
        lock=True,
    )
    if row is None:
        raise AppError(
            code="APPROVAL_LINK_INVALID",
            message="This approval link is invalid or is not available to this workspace.",
            status_code=404,
        )
    action_token, item, _branch_code, _branch_name, _requester_name = row
    status = _token_status(action_token, item, now)
    if status != "available":
        raise AppError(
            code="APPROVAL_LINK_UNAVAILABLE",
            message=f"This approval link is {status.replace('_', ' ')}.",
            status_code=409 if status == "request_closed" else 410,
        )
    await review_product_request(
        db,
        principal=principal,
        item=item,
        payload=ProductRequestUpdate(
            status=payload.status,
            product_id=payload.product_id,
            approved_quantity=payload.approved_quantity,
            admin_note=payload.admin_note,
        ),
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
        commit=False,
    )
    action_token.used_at = now
    await db.execute(
        update(ApprovalActionToken)
        .where(
            ApprovalActionToken.product_request_id == item.id,
            ApprovalActionToken.tenant_id == principal.tenant_id,
            ApprovalActionToken.id != action_token.id,
            ApprovalActionToken.used_at.is_(None),
            ApprovalActionToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    await db.commit()
    refreshed = await _approval_row(
        db,
        raw_token=token,
        tenant_id=principal.tenant_id,
    )
    if refreshed is None:  # pragma: no cover - protected by the transaction above
        raise AppError(
            code="APPROVAL_LINK_INVALID",
            message="This approval link is no longer available.",
            status_code=404,
        )
    return _response(refreshed, datetime.now(UTC))
