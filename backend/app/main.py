import logging
import re
import time
from contextlib import asynccontextmanager
from uuid import uuid4
from fastapi.responses import JSONResponse

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_router
from app.core.settings import settings
from app.core.constants import API_TAGS
from app.db.session import engine
from app.core.logging_config import configure_logging
from app.core.rate_limit import check_request_limit
from app.core.startup import validate_database_schema

logger = logging.getLogger("expensepilot.api")
REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9._-]{1,64}")


def request_id_for(value: str | None) -> str:
    if value and REQUEST_ID_PATTERN.fullmatch(value):
        return value
    return str(uuid4())


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging(settings.log_level)
    revision = await validate_database_schema(engine)
    logger.info("database_schema_ready revision=%s", revision)
    rate_limit_client = None
    if settings.rate_limit_enabled:
        try:
            from redis.asyncio import Redis
            rate_limit_client = Redis.from_url(
                settings.redis_url,
                socket_connect_timeout=settings.redis_socket_timeout_seconds,
                socket_timeout=settings.redis_socket_timeout_seconds,
                health_check_interval=30,
                decode_responses=True,
            )
        except ImportError:
            raise RuntimeError("Redis client dependency is required when production rate limiting is enabled.") from None
        _app.state.rate_limit_client = rate_limit_client
    try:
        yield
    finally:
        if rate_limit_client is not None:
            await rate_limit_client.aclose()
        await engine.dispose()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    openapi_tags=API_TAGS,
    description="""
Expense Pilot API

A production-grade AI Expense Intelligence Platform.

Features:
- Expense Management
- Receipt Processing
- AI Insights
- Reports
- Authentication
""",
    docs_url="/docs" if settings.docs_enabled else None,
    redoc_url="/redoc" if settings.docs_enabled else None,
    openapi_url="/openapi.json" if settings.docs_enabled else None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.frontend_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count", "X-Limit", "X-Offset"],
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request_id_for(request.headers.get("X-Request-ID"))
    request.state.request_id = request_id
    started = time.perf_counter()
    try:
        if settings.rate_limit_enabled and hasattr(request.app.state, "rate_limit_client"):
            result = await check_request_limit(request, request.app.state.rate_limit_client)
            if result.unavailable:
                response = JSONResponse(status_code=503, content={
                    "error_code": "RATE_LIMIT_UNAVAILABLE",
                    "message": "Request protection is temporarily unavailable.",
                    "details": {},
                    "request_id": request_id,
                })
            elif not result.allowed:
                response = JSONResponse(status_code=429, headers={"Retry-After": str(result.retry_after)}, content={
                    "error_code": "RATE_LIMITED",
                    "message": "Too many requests. Try again later.",
                    "details": {},
                    "request_id": request_id,
                })
            else:
                response = await call_next(request)
        else:
            response = await call_next(request)
    except Exception as exc:
        logger.error("Unhandled request failure request_id=%s method=%s path=%s error_type=%s", request_id, request.method, request.url.path, type(exc).__name__)
        response = JSONResponse(status_code=500, content={"error_code": "INTERNAL_ERROR", "message": "An unexpected error occurred", "details": {}, "request_id": request_id})
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if settings.environment == "production":
        response.headers["Strict-Transport-Security"] = f"max-age={settings.hsts_max_age_seconds}; includeSubDomains"
    logger.info("request_id=%s method=%s path=%s status=%s duration_ms=%.1f", request_id, request.method, request.url.path, response.status_code, (time.perf_counter() - started) * 1000)
    return response


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(request: Request, exc: StarletteHTTPException):
    codes = {401: "UNAUTHENTICATED", 403: "FORBIDDEN", 404: "NOT_FOUND", 409: "CONFLICT", 413: "PAYLOAD_TOO_LARGE", 415: "UNSUPPORTED_MEDIA_TYPE", 422: "VALIDATION_ERROR"}
    message = exc.detail if isinstance(exc.detail, str) else "Request failed"
    return JSONResponse(status_code=exc.status_code, headers=exc.headers, content={"error_code": codes.get(exc.status_code, "REQUEST_ERROR"), "message": message, "details": {}, "request_id": getattr(request.state, "request_id", None)})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    details = [{"loc": list(error.get("loc", ())), "type": error.get("type"), "msg": error.get("msg")} for error in exc.errors()]
    return JSONResponse(status_code=422, content={"error_code": "VALIDATION_ERROR", "message": "Request validation failed", "details": {"errors": details}, "request_id": getattr(request.state, "request_id", None)})



app.include_router(
    api_router,
    prefix=settings.api_v1_prefix,
)

    
@app.get("/", tags=["Root"])
def root():
    payload = {
        "application": settings.app_name,
        "version": settings.app_version,
        "health": f"{settings.api_v1_prefix}/health",
        "status": "running",
    }
    if settings.docs_enabled:
        payload["docs"] = "/docs"
    return payload
