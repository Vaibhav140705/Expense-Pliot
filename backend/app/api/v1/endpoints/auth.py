from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db
from app.core.security import create_csrf_token, hash_password, verify_csrf_token, verify_password
from app.core.settings import settings
from app.models.user import User
from app.repositories.auth_repository import AuthRepository
from app.schemas.user import PasswordChange, TokenResponse, UserProfileUpdate, UserRegister, UserResponse, UserLogin
from app.services.audit_service import record_audit, utcnow
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(settings.refresh_cookie_name, token, httponly=True, secure=settings.refresh_cookie_secure, samesite=settings.cookie_samesite, path=settings.auth_cookie_path, domain=settings.cookie_domain, max_age=settings.refresh_token_expire_days * 86400)
    response.set_cookie(settings.csrf_cookie_name, create_csrf_token(), httponly=False, secure=settings.refresh_cookie_secure, samesite=settings.cookie_samesite, path="/", domain=settings.cookie_domain, max_age=settings.refresh_token_expire_days * 86400)


def _clear_cookies(response: Response) -> None:
    response.delete_cookie(settings.refresh_cookie_name, path=settings.auth_cookie_path, domain=settings.cookie_domain, secure=settings.refresh_cookie_secure, httponly=True, samesite=settings.cookie_samesite)
    response.delete_cookie(settings.csrf_cookie_name, path="/", domain=settings.cookie_domain, secure=settings.refresh_cookie_secure, samesite=settings.cookie_samesite)


def _check_csrf(request: Request) -> None:
    cookie = request.cookies.get(settings.csrf_cookie_name)
    header = request.headers.get(settings.csrf_header_name)
    if not cookie or cookie != header or not verify_csrf_token(cookie):
        raise HTTPException(status_code=403, detail="CSRF validation failed")


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(data: UserRegister, request: Request, db: AsyncSession = Depends(get_db)):
    try:
        return await AuthService.register(db, data, getattr(request.state, "request_id", None))
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/login", response_model=TokenResponse)
async def login(data: UserLogin, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    try:
        user = await AuthService.authenticate(db, data.email, data.password)
        access, refresh = await AuthService.issue_session(db, user, getattr(request.state, "request_id", None))
    except ValueError as exc:
        record_audit(db, actor_id=None, action="auth.login_failed", resource_type="authentication", resource_id=None, request_id=getattr(request.state, "request_id", None))
        await db.commit()
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    _set_refresh_cookie(response, refresh)
    return TokenResponse(access_token=access, expires_in=settings.access_token_expire_minutes * 60)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    _check_csrf(request)
    raw = request.cookies.get(settings.refresh_cookie_name)
    if not raw:
        raise HTTPException(status_code=401, detail="Refresh session is unavailable")
    try:
        access, rotated, _user = await AuthService.rotate(db, raw, getattr(request.state, "request_id", None))
    except ValueError as exc:
        _clear_cookies(response)
        raise HTTPException(status_code=401, detail=str(exc)) from exc
    _set_refresh_cookie(response, rotated)
    return TokenResponse(access_token=access, expires_in=settings.access_token_expire_minutes * 60)


@router.post("/logout", status_code=204)
async def logout(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    _check_csrf(request)
    raw = request.cookies.get(settings.refresh_cookie_name)
    if raw:
        await AuthService.logout(db, raw, getattr(request.state, "request_id", None))
    _clear_cookies(response)


@router.get("/me", response_model=UserResponse)
async def get_profile(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserResponse)
async def update_profile(data: UserProfileUpdate, request: Request, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    user.name = data.name.strip()
    user.updated_at = utcnow()
    record_audit(db, actor_id=user.id, action="user.profile_update", resource_type="user", resource_id=user.id, request_id=getattr(request.state, "request_id", None), metadata={"fields": ["name"]})
    await db.commit()
    await db.refresh(user)
    return user


@router.post("/password", status_code=204)
async def change_password(data: PasswordChange, request: Request, response: Response, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    user.password_hash = hash_password(data.new_password)
    user.updated_at = utcnow()
    await AuthRepository.revoke_user_sessions(db, user.id, utcnow())
    record_audit(db, actor_id=user.id, action="user.password_change", resource_type="user", resource_id=user.id, request_id=getattr(request.state, "request_id", None))
    await db.commit()
    _clear_cookies(response)
