from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "foresignal",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        "app.tasks.ingestion_tasks",
        "app.tasks.scoring_tasks",
        "app.tasks.engagement_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    result_expires=3600,
    broker_connection_retry_on_startup=True,
)

celery_app.conf.beat_schedule = {
    "signal-ingestion": {
        "task": "app.tasks.ingestion_tasks.schedule_ingestion_for_all_orgs",
        "schedule": crontab(minute="*/15"),
    },
    "signal-scoring": {
        "task": "app.tasks.scoring_tasks.schedule_scoring_for_all_orgs",
        "schedule": crontab(minute="*/20"),
    },
    "monthly-signal-reset": {
        "task": "app.tasks.engagement_tasks.reset_monthly_signal_counts",
        "schedule": crontab(day_of_month=1, hour=0, minute=0),
    },
    "check-pending-replies": {
        "task": "app.tasks.engagement_tasks.schedule_pending_reply_checks",
        "schedule": crontab(minute=0),  # Every hour
    },
    "daily-outcome-learning": {
        "task": "app.tasks.engagement_tasks.schedule_outcome_processing",
        "schedule": crontab(hour=2, minute=0),  # Daily at 2 AM UTC
    },
}

# Import task modules so workers and one-off checks register tasks reliably.
# Celery's autodiscovery does not import arbitrary modules inside app.tasks.
from app.tasks import engagement_tasks, ingestion_tasks, scoring_tasks  # noqa: E402,F401
