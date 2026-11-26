from fastapi import APIRouter, Depends

from app.api.dependencies import require_roles
from app.models.user import User

router = APIRouter(prefix="/admin", tags=["Administration"])


@router.get("/health")
async def admin_health(_user: User = Depends(require_roles("admin"))):
    return {"status": "available"}
