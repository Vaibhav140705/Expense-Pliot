import asyncio
from datetime import datetime, timezone

from fastapi import Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_app_info
from app.api.dependencies import get_db
from app.core.settings import settings
from fastapi import APIRouter
from app.schemas.health import HealthResponse

router = APIRouter()


@router.get(
    "/health",
    response_model=HealthResponse,
    tags=["Health"],
)
def health_check(
    app_info: dict = Depends(get_app_info),
):
    return {
        "status": "healthy",
        **app_info,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/health/live", response_model=HealthResponse, tags=["Health"])
def liveness_check(app_info: dict = Depends(get_app_info)):
    return {
        "status": "healthy",
        **app_info,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/health/ready", tags=["Health"])
async def readiness_check(request: Request, db: AsyncSession = Depends(get_db)):
    checks = {"database": "unavailable", "redis": "unavailable"}
    try:
        await asyncio.wait_for(db.execute(text("SELECT 1")), timeout=2.0)
        checks["database"] = "healthy"
    except Exception:
        pass

    redis_client = None
    try:
        from redis.asyncio import Redis

        redis_client = Redis.from_url(
            settings.redis_url,
            socket_connect_timeout=settings.redis_socket_timeout_seconds,
            socket_timeout=settings.redis_socket_timeout_seconds,
            decode_responses=True,
        )
        await asyncio.wait_for(redis_client.ping(), timeout=settings.redis_socket_timeout_seconds + 0.5)
        checks["redis"] = "healthy"
    except Exception:
        pass
    finally:
        if redis_client is not None:
            await redis_client.aclose()

    ready = all(value == "healthy" for value in checks.values())
    body = {
        "status": "ready" if ready else "not_ready",
        "application": settings.app_name,
        "version": settings.app_version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "checks": checks,
    }
    return JSONResponse(status_code=200 if ready else 503, content=body)
