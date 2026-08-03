from datetime import datetime, timezone
from fastapi import Depends
from app.api.dependencies import get_app_info
from fastapi import APIRouter
from app.core.settings import settings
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
        "version": settings.app_version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }