from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.security import RefreshToken
from app.models.user import User


class AuthRepository:
    @staticmethod
    async def user_by_id(db: AsyncSession, user_id: int) -> User | None:
        return await db.get(User, user_id)

    @staticmethod
    async def user_by_email(db: AsyncSession, email: str) -> User | None:
        return await db.scalar(select(User).where(func.lower(User.email) == email.lower()))

    @staticmethod
    async def refresh_by_digest(db: AsyncSession, digest: str, *, lock: bool = False) -> RefreshToken | None:
        query = select(RefreshToken).where(RefreshToken.token_hash == digest)
        if lock:
            query = query.with_for_update()
        return await db.scalar(query)

    @staticmethod
    async def revoke_family(db: AsyncSession, family_id: str, revoked_at: datetime) -> None:
        await db.execute(update(RefreshToken).where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=revoked_at))

    @staticmethod
    async def revoke_user_sessions(db: AsyncSession, user_id: int, revoked_at: datetime) -> None:
        await db.execute(update(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=revoked_at))

