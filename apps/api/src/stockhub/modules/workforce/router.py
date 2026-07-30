import uuid
from datetime import date
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from stockhub.core.config import get_settings
from stockhub.core.database import get_db
from stockhub.core.errors import AppError
from stockhub.modules.identity.dependencies import Principal, require_permission
from stockhub.modules.workforce.assistant import (
    answer_employee_question,
    answer_manager_team_question,
    delete_conversation,
    get_conversation,
    list_conversations,
)
from stockhub.modules.workforce.schemas import (
    ConversationDetail,
    ConversationSummary,
    CopilotRequest,
    CopilotResponse,
    EmployeeCreate,
    EmployeeResponse,
    EmployeeUpdate,
    PerformanceResponse,
    TargetResponse,
    TargetUpsert,
    TranscriptionResponse,
)
from stockhub.modules.workforce.service import (
    answer_copilot,
    create_employee,
    list_employees,
    performance,
    update_employee,
    upsert_target,
)

router = APIRouter(prefix="/workforce", tags=["Workforce"])


@router.get("/employees", response_model=list[EmployeeResponse])
async def employees(
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("employees.read"))],
    branch_id: uuid.UUID | None = None,
) -> list[EmployeeResponse]:
    return await list_employees(db, principal=principal, branch_id=branch_id)


@router.post("/employees", response_model=EmployeeResponse, status_code=201)
async def add_employee(
    payload: EmployeeCreate,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("employees.manage"))],
) -> EmployeeResponse:
    return await create_employee(
        db,
        principal=principal,
        payload=payload,
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
    )


@router.patch("/employees/{user_id}", response_model=EmployeeResponse)
async def change_employee(
    user_id: uuid.UUID,
    payload: EmployeeUpdate,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("employees.manage"))],
) -> EmployeeResponse:
    return await update_employee(
        db,
        principal=principal,
        user_id=user_id,
        payload=payload,
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
    )


@router.put("/targets", response_model=TargetResponse)
async def save_target(
    payload: TargetUpsert,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("targets.manage"))],
) -> TargetResponse:
    return await upsert_target(
        db,
        principal=principal,
        payload=payload,
        request_id=request.state.request_id,
        ip_address=request.client.host if request.client else None,
    )


@router.get("/performance", response_model=PerformanceResponse)
async def team_performance(
    period_start: Annotated[date, Query()],
    period_end: Annotated[date, Query()],
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("performance.read"))],
    branch_id: uuid.UUID | None = None,
) -> PerformanceResponse:
    return await performance(
        db,
        principal=principal,
        period_start=period_start,
        period_end=period_end,
        branch_id=branch_id,
    )


@router.get("/performance/me", response_model=PerformanceResponse)
async def my_performance(
    period_start: Annotated[date, Query()],
    period_end: Annotated[date, Query()],
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("performance.self"))],
) -> PerformanceResponse:
    return await performance(
        db,
        principal=principal,
        period_start=period_start,
        period_end=period_end,
        user_id=principal.user_id,
    )


@router.post("/copilot", response_model=CopilotResponse)
async def copilot(
    payload: CopilotRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("reports.company"))],
) -> CopilotResponse:
    return await answer_copilot(db, principal=principal, payload=payload)


@router.post("/copilot/me", response_model=CopilotResponse)
async def employee_copilot(
    payload: CopilotRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("performance.self"))],
) -> CopilotResponse:
    return await answer_employee_question(db, principal=principal, payload=payload)


@router.post("/copilot/manager", response_model=CopilotResponse)
async def manager_team_copilot(
    payload: CopilotRequest,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("performance.read"))],
) -> CopilotResponse:
    return await answer_manager_team_question(
        db,
        principal=principal,
        payload=payload,
    )


@router.get("/copilot/conversations", response_model=list[ConversationSummary])
async def conversations(
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("reports.company"))],
) -> list[ConversationSummary]:
    return await list_conversations(db, principal=principal)


@router.get("/copilot/conversations/{conversation_id}", response_model=ConversationDetail)
async def conversation(
    conversation_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("reports.company"))],
) -> ConversationDetail:
    return await get_conversation(
        db, principal=principal, conversation_id=conversation_id
    )


@router.delete("/copilot/conversations/{conversation_id}", status_code=204)
async def remove_conversation(
    conversation_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    principal: Annotated[Principal, Depends(require_permission("reports.company"))],
) -> Response:
    await delete_conversation(
        db, principal=principal, conversation_id=conversation_id
    )
    return Response(status_code=204)


@router.post("/copilot/transcribe", response_model=TranscriptionResponse)
async def transcribe(
    request: Request,
    _principal: Annotated[Principal, Depends(require_permission("performance.read"))],
) -> TranscriptionResponse:
    settings = get_settings()
    if settings.openai_api_key is None:
        raise AppError(
            code="TRANSCRIPTION_NOT_CONFIGURED",
            message=(
                "Hosted transcription needs STOCKHUB_OPENAI_API_KEY. "
                "Browser voice recognition remains available without a key."
            ),
            status_code=503,
        )
    content_type = request.headers.get("content-type", "audio/webm").split(";")[0]
    allowed = {
        "audio/webm",
        "audio/wav",
        "audio/x-wav",
        "audio/mpeg",
        "audio/mp4",
        "audio/ogg",
    }
    if content_type not in allowed:
        raise AppError(
            code="UNSUPPORTED_AUDIO_TYPE",
            message="Use WebM, WAV, MP3, MP4, or OGG audio.",
            status_code=415,
        )
    audio = await request.body()
    if not audio or len(audio) > 15 * 1024 * 1024:
        raise AppError(
            code="INVALID_AUDIO_SIZE",
            message="Audio must be between 1 byte and 15 MB.",
            status_code=422,
        )
    extension = {
        "audio/webm": "webm",
        "audio/wav": "wav",
        "audio/x-wav": "wav",
        "audio/mpeg": "mp3",
        "audio/mp4": "mp4",
        "audio/ogg": "ogg",
    }[content_type]
    try:
        async with httpx.AsyncClient(timeout=settings.openai_timeout_seconds) as client:
            response = await client.post(
                "https://api.openai.com/v1/audio/transcriptions",
                headers={
                    "Authorization": (
                        f"Bearer {settings.openai_api_key.get_secret_value()}"
                    )
                },
                data={"model": settings.openai_transcription_model, "language": "en"},
                files={"file": (f"manager-question.{extension}", audio, content_type)},
            )
            response.raise_for_status()
            text = response.json().get("text")
    except (httpx.HTTPError, TypeError, ValueError) as exc:
        raise AppError(
            code="TRANSCRIPTION_FAILED",
            message="The audio transcription service is temporarily unavailable.",
            status_code=502,
        ) from exc
    if not isinstance(text, str) or not text.strip():
        raise AppError(
            code="TRANSCRIPTION_EMPTY",
            message="No speech was detected in the recording.",
            status_code=422,
        )
    return TranscriptionResponse(text=text.strip(), provider="openai-transcription")
