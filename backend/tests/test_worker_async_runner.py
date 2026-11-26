"""Worker-loop isolation regression tests."""
from __future__ import annotations

import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

os.environ.setdefault("DEBUG", "true")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")

from app.db import session
from app.workers.async_runner import run_async_task


class WorkerAsyncRunnerTests(unittest.TestCase):
    def test_disposes_async_engine_after_each_celery_event_loop(self):
        dispose = AsyncMock()
        with patch.object(session, "engine", SimpleNamespace(dispose=dispose)):
            self.assertEqual(run_async_task(self._value(1)), 1)
            self.assertEqual(run_async_task(self._value(2)), 2)
        self.assertEqual(dispose.await_count, 2)

    @staticmethod
    async def _value(value: int) -> int:
        return value


if __name__ == "__main__":
    unittest.main()
