"""Celery entry point. Importing the API does not require Celery or Redis."""
from app.core.settings import settings
from app.core.logging_config import configure_logging

try:
    from celery import Celery
    from celery.signals import setup_logging
except ImportError as exc:  # pragma: no cover - exercised in minimal dev installs
    raise RuntimeError("Install the backend Celery Redis extra to run workers.") from exc

celery_app = Celery(
    "expensepilot",
    broker=settings.celery_broker_url or settings.redis_url,
    backend=settings.celery_result_backend,
)


@setup_logging.connect
def configure_worker_logging(loglevel=None, **_kwargs):
    configure_logging(settings.log_level)


celery_app.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_cancel_long_running_tasks_on_connection_loss=True,
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_track_started=True,
    task_ignore_result=True,
    broker_connection_retry_on_startup=True,
    broker_connection_timeout=settings.redis_socket_timeout_seconds,
    broker_transport_options={
        "visibility_timeout": 7200,
        "socket_connect_timeout": settings.redis_socket_timeout_seconds,
        "socket_timeout": settings.redis_socket_timeout_seconds,
    },
    task_publish_retry=True,
    task_publish_retry_policy={"max_retries": 3, "interval_start": 0.5, "interval_step": 1, "interval_max": 3},
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=100,
    task_soft_time_limit=540,
    task_time_limit=600,
    task_default_queue="receipt-processing",
    task_routes={
        "expensepilot.process_receipt": {"queue": "receipt-processing"},
        "expensepilot.analyze_receipt": {"queue": "ai-processing"},
        "expensepilot.dispatch_pending_receipts": {"queue": "maintenance"},
        "expensepilot.dispatch_pending_ai": {"queue": "maintenance"},
    },
    beat_schedule={
        "dispatch-pending-receipt-outbox": {
            "task": "expensepilot.dispatch_pending_receipts",
            "schedule": 60.0,
        },
        "dispatch-pending-ai-outbox": {
            "task": "expensepilot.dispatch_pending_ai",
            "schedule": 60.0,
        },
    },
)

import app.workers.receipt_tasks  # noqa: E402,F401
import app.workers.ai_tasks  # noqa: E402,F401
