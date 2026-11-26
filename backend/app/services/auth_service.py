from datetime import timedelta
from uuid import uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, create_refresh_secret, hash_password, token_digest, verify_password
from app.core.settings import settings
from app.models.security import RefreshToken
from app.models.user import User
from app.repositories.auth_repository import AuthRepository
from app.schemas.user import UserRegister
from app.services.audit_service import record_audit, utcnow


class AuthService:
    @staticmethod
    async def register(db: AsyncSession, data: UserRegister, request_id: str | None = None) -> User:
        email = data.email.lower()
        if await AuthRepository.user_by_email(db, email) is not None:
            raise ValueError("Email already registered")
        user = User(name=data.name, email=email, password_hash=hash_password(data.password), role="user", is_active=True)
        db.add(user)
        try:
            await db.flush()
            record_audit(db, actor_id=user.id, action="auth.register", resource_type="user", resource_id=user.id, request_id=request_id)
            await db.commit()
            await db.refresh(user)
        except IntegrityError:
            await db.rollback()
            raise ValueError("Email already registered") from None
        except Exception:
            await db.rollback()
            raise
        return user

    @staticmethod
    async def authenticate(db: AsyncSession, email: str, password: str) -> User:
        user = await AuthRepository.user_by_email(db, email)
        if user is None or not user.is_active or not verify_password(password, user.password_hash):
            raise ValueError("Invalid email or password")
        return user

    @staticmethod
    async def issue_session(db: AsyncSession, user: User, request_id: str | None = None) -> tuple[str, str]:
        raw = create_refresh_secret()
        digest = token_digest(raw)
        now = utcnow()
        db.add(RefreshToken(user_id=user.id, token_hash=digest, family_id=str(uuid4()), created_at=now, expires_at=now + timedelta(days=settings.refresh_token_expire_days)))
        record_audit(db, actor_id=user.id, action="auth.login", resource_type="user", resource_id=user.id, request_id=request_id)
        await db.commit()
        return create_access_token({"sub": str(user.id), "role": user.role}), raw

    @staticmethod
    async def rotate(db: AsyncSession, raw: str, request_id: str | None = None) -> tuple[str, str, User]:
        digest = token_digest(raw)
        row = await AuthRepository.refresh_by_digest(db, digest, lock=True)
        now = utcnow()
        if row is None:
            raise ValueError("Invalid refresh token")
        if row.revoked_at is not None:
            await AuthRepository.revoke_family(db, row.family_id, now)
            record_audit(db, actor_id=row.user_id, action="auth.refresh_reuse", resource_type="refresh_token_family", resource_id=row.family_id, request_id=request_id)
            await db.commit()
            raise ValueError("Refresh token reuse detected")
        if row.expires_at <= now:
            row.revoked_at = now
            await db.commit()
            raise ValueError("Refresh token expired")
        user = await AuthRepository.user_by_id(db, row.user_id)
        if user is None or not user.is_active:
            row.revoked_at = now
            await db.commit()
            raise ValueError("Account is unavailable")
        new_raw = create_refresh_secret()
        new_digest = token_digest(new_raw)
        row.revoked_at = now
        row.replaced_by_hash = new_digest
        db.add(RefreshToken(user_id=user.id, token_hash=new_digest, family_id=row.family_id, created_at=now, expires_at=now + timedelta(days=settings.refresh_token_expire_days)))
        record_audit(db, actor_id=user.id, action="auth.refresh", resource_type="refresh_token_family", resource_id=row.family_id, request_id=request_id)
        await db.commit()
        return create_access_token({"sub": str(user.id), "role": user.role}), new_raw, user

    @staticmethod
    async def logout(db: AsyncSession, raw: str, request_id: str | None = None) -> None:
        row = await AuthRepository.refresh_by_digest(db, token_digest(raw), lock=True)
        if row is not None and row.revoked_at is None:
            now = utcnow()
            row.revoked_at = now
            record_audit(db, actor_id=row.user_id, action="auth.logout", resource_type="refresh_token_family", resource_id=row.family_id, request_id=request_id)
            await db.commit()
