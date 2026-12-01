from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "socialsync",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    timezone="UTC",
    enable_utc=True,
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    beat_schedule={
        "dispatch-due-scheduled-posts": {
            "task": "app.workers.tasks.dispatch_due_scheduled_posts",
            "schedule": 30.0,
        },
    },
)

