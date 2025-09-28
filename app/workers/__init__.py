from __future__ import annotations

from celery import Celery

from app.core.config import settings

celery_app = Celery("interview_analyzer")
celery_app.conf.broker_url = settings.broker_url
celery_app.conf.result_backend = settings.result_backend
celery_app.conf.task_serializer = "json"
celery_app.conf.result_serializer = "json"
celery_app.conf.accept_content = ["json"]
celery_app.conf.timezone = "UTC"
celery_app.conf.enable_utc = True


@celery_app.task(name="interviews.process")
def process_interview(interview_id: str) -> None:  # pragma: no cover - placeholder
    """Entry point for the interview processing pipeline."""
    # TODO: fetch interview, trigger pipeline stages.
    return None
