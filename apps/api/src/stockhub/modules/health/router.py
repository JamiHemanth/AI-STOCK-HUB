from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from redis.asyncio import Redis

from stockhub.core.database import database_ready
from stockhub.core.redis import get_redis

router = APIRouter(tags=["Health"])


@router.get("/health/live")
async def liveness() -> dict[str, str]:
    return {"status": "alive"}


@router.get("/health/ready")
async def readiness(
    response: Response, redis: Annotated[Redis, Depends(get_redis)]
) -> dict[str, object]:
    postgres_ok = await database_ready()
    try:
        redis_ok = bool(await redis.ping())
    except Exception:
        redis_ok = False
    ready = postgres_ok and redis_ok
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "ready" if ready else "degraded", "postgres": postgres_ok, "redis": redis_ok}
