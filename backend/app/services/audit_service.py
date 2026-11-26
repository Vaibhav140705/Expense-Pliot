from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.security import AuditLog


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def record_audit(db: AsyncSession, *, actor_id: int | None, action: str, resource_type: str, resource_id: str | int | None, request_id: str | None = None, metadata: dict | None = None) -> None:
    db.add(AuditLog(actor_id=actor_id, action=action, resource_type=resource_type, resource_id=str(resource_id) if resource_id is not None else None, request_id=request_id, metadata_json=metadata, created_at=utcnow()))
