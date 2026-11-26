"""Exit nonzero unless a Celery worker responds to a bounded ping."""

from __future__ import annotations

import sys

from app.workers.celery_app import celery_app


def main() -> int:
    try:
        replies = celery_app.control.ping(timeout=3.0)
    except Exception:
        return 1
    return 0 if replies else 1


if __name__ == "__main__":
    sys.exit(main())
