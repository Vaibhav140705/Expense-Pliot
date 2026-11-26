"""Redis-backed fixed-window limits for sensitive API write endpoints."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from fastapi import Request

from app.core.settings import settings


WINDOW_SCRIPT = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
return count
"""


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    retry_after: int
    unavailable: bool = False


def limit_for_request(request: Request) -> tuple[str, int] | None:
    path = request.url.path
    if request.method != "POST":
        return None
    if path in {f"{settings.api_v1_prefix}/auth/login", f"{settings.api_v1_prefix}/auth/register"}:
        return "auth", settings.auth_rate_limit
    if path == f"{settings.api_v1_prefix}/auth/refresh":
        return "refresh", settings.auth_rate_limit * 3
    if path == f"{settings.api_v1_prefix}/receipts/upload":
        return "upload", settings.upload_rate_limit
    if path.startswith(f"{settings.api_v1_prefix}/receipts/") and path.endswith("/analyze"):
        return "ai", settings.ai_rate_limit
    return None


async def check_request_limit(request: Request, client) -> RateLimitResult:
    bucket = limit_for_request(request)
    if bucket is None:
        return RateLimitResult(allowed=True, retry_after=0)
    category, limit = bucket
    address = request.client.host if request.client else "unknown"
    address_hash = hashlib.sha256(address.encode("utf-8")).hexdigest()[:24]
    key = f"expensepilot:rate:{category}:{address_hash}"
    try:
        count = int(await client.eval(WINDOW_SCRIPT, 1, key, settings.rate_limit_window_seconds))
    except Exception:
        return RateLimitResult(allowed=False, retry_after=settings.rate_limit_window_seconds, unavailable=True)
    return RateLimitResult(
        allowed=count <= limit,
        retry_after=settings.rate_limit_window_seconds,
    )
