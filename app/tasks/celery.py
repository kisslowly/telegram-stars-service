from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "stars_service",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=[
        "app.tasks.payment_tasks",
        "app.tasks.retry_tasks",
        "app.tasks.notifications",
        "app.tasks.cleanup_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_default_queue="default",
    task_routes={
        "app.tasks.payment_tasks.*": {"queue": "payments"},
        "app.tasks.payment_tasks.task_send_stars_for_order": {"queue": "stars"},
        "app.tasks.retry_tasks.*": {"queue": "retries"},
        "app.tasks.notifications.*": {"queue": "notifications"},
        "app.tasks.cleanup_tasks.*": {"queue": "cleanup"},
    },
)

celery_app.conf.beat_schedule = {
    "expire-stale-orders-every-5-minutes": {
        "task": "app.tasks.cleanup_tasks.task_expire_stale_orders",
        "schedule": crontab(minute="*/5"),
    },
    "cleanup-expired-cache-hourly": {
        "task": "app.tasks.cleanup_tasks.task_cleanup_expired_cache",
        "schedule": crontab(minute=0),
    },
    "archive-logs-daily": {
        "task": "app.tasks.cleanup_tasks.task_archive_logs",
        "schedule": crontab(hour=3, minute=0),
    },
}
