"""Run a Celery coroutine with an async SQLAlchemy pool scoped to its loop."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import Coroutine
from typing import Any, TypeVar

logger = logging.getLogger("expensepilot.worker")
ResultT = TypeVar("ResultT")


def run_async_task(awaitable: Coroutine[Any, Any, ResultT]) -> ResultT:
    async def run() -> ResultT:
        try:
            return await awaitable
        finally:
            # Celery's synchronous prefork worker calls a task in a fresh event
            # loop. Dispose pooled asyncpg connections before that loop closes
            # so a later task cannot reuse a Future bound to the prior loop.
            from app.db.session import engine

            try:
                await engine.dispose()
            except Exception as exc:
                logger.warning("worker_db_pool_dispose_failed error_type=%s", type(exc).__name__)

    return asyncio.run(run())
