from typing import Annotated, Literal, TypedDict

from fastapi import APIRouter, Cookie, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.config import Settings, get_settings
from stockhub.core.database import get_db
from stockhub.core.errors import AppError
from stockhub.modules.identity.dependencies import Principal, get_current_principal, require_csrf
from stockhub.modules.identity.models import UserSession
from stockhub.modules.identity.schemas import CurrentUserResponse, LoginRequest, SessionResponse
from stockhub.modules.identity.service import authenticate, rotate_refresh_token

router = APIRouter(prefix="/auth", tags=["Authentication"])


class CookieOptions(TypedDict):
    secure: bool
    samesite: Literal["lax", "strict", "none"]
    domain: str | None


def _set_session_cookies(
    response: Response, settings: Settings, access: str, refresh: str, csrf: str
) -> None:
    common: CookieOptions = {
        "secure": settings.cookie_secure,
        "samesite": "lax",
        "domain": settings.cookie_domain,
    }
    response.set_cookie(
        "stockhub_access",
        access,
        httponly=True,
        max_age=settings.access_token_minutes * 60,
        path="/",
        **common,
    )
    response.set_cookie(
        "stockhub_refresh",
        refresh,
        httponly=True,
        max_age=settings.refresh_token_days * 86400,
        path=f"{settings.api_prefix}/auth",
        **common,
    )
    response.set_cookie(
        "stockhub_csrf",
        csrf,
        httponly=False,
        max_age=settings.access_token_minutes * 60,
        path="/",
        **common,
    )


def _clear_session_cookies(response: Response, settings: Settings) -> None:
    response.delete_cookie("stockhub_access", path="/", domain=settings.cookie_domain)
    response.delete_cookie(
        "stockhub_refresh", path=f"{settings.api_prefix}/auth", domain=settings.cookie_domain
    )
    response.delete_cookie("stockhub_csrf", path="/", domain=settings.cookie_domain)


@router.post("/login", response_model=SessionResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> SessionResponse:
    result = await authenticate(
        db,
        settings=settings,
        tenant_slug=payload.tenant,
        email=str(payload.email),
        password=payload.password,
        device_id=payload.device_id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        request_id=request.state.request_id,
    )
    _set_session_cookies(
        response,
        settings,
        result.token_pair.access_token,
        result.token_pair.refresh_token,
        result.token_pair.csrf_token,
    )
    return SessionResponse(
        user_id=result.user.id,
        tenant_id=result.user.tenant_id,
        display_name=result.user.display_name,
        email=result.user.email,
        permissions=[],
        branch_ids=[],
        access_expires_at=result.token_pair.access_expires_at,
    )


@router.post("/refresh", response_model=SessionResponse)
async def refresh(
    request: Request,
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    refresh_token: Annotated[str | None, Cookie(alias="stockhub_refresh")] = None,
) -> SessionResponse:
    if not refresh_token:
        raise AppError(
            code="INVALID_REFRESH_TOKEN", message="The refresh token is invalid.", status_code=401
        )
    result = await rotate_refresh_token(
        db,
        settings=settings,
        refresh_token=refresh_token,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        request_id=request.state.request_id,
    )
    _set_session_cookies(
        response,
        settings,
        result.token_pair.access_token,
        result.token_pair.refresh_token,
        result.token_pair.csrf_token,
    )
    return SessionResponse(
        user_id=result.user.id,
        tenant_id=result.user.tenant_id,
        display_name=result.user.display_name,
        email=result.user.email,
        permissions=[],
        branch_ids=[],
        access_expires_at=result.token_pair.access_expires_at,
    )


@router.post("/logout", status_code=204)
async def logout(
    response: Response,
    db: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    principal: Annotated[Principal, Depends(require_csrf)],
) -> None:
    session = await db.get(UserSession, principal.session_id, with_for_update=True)
    if session is not None and session.revoked_at is None:
        from datetime import UTC, datetime

        session.revoked_at = datetime.now(UTC)
        session.revoke_reason = "user_logout"
        await db.commit()
    _clear_session_cookies(response, settings)


@router.get("/me", response_model=CurrentUserResponse)
async def current_user(
    principal: Annotated[Principal, Depends(get_current_principal)],
) -> CurrentUserResponse:
    return CurrentUserResponse(
        user_id=principal.user_id,
        tenant_id=principal.tenant_id,
        display_name=principal.display_name,
        email=principal.email,
        permissions=sorted(principal.permissions),
        branch_ids=sorted(principal.branch_ids, key=str),
    )
