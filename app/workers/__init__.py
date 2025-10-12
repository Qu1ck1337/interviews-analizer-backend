from __future__ import annotations

import asyncio
import logging
from uuid import UUID

from celery import Celery

from app.core.config import settings
from app.workers.pipeline import run_pipeline

logger = logging.getLogger(__name__)

celery_app = Celery("interview_analyzer")
celery_app.conf.broker_url = settings.broker_url
celery_app.conf.result_backend = settings.result_backend
celery_app.conf.task_serializer = "json"
celery_app.conf.result_serializer = "json"
celery_app.conf.accept_content = ["json"]
celery_app.conf.timezone = "UTC"
celery_app.conf.enable_utc = True


@celery_app.task(name="interviews.process", bind=True)
def process_interview(self, interview_id: str, job_id: str | None = None, **kwargs) -> None:
    """Celery entry point that bridges the async pipeline."""
    try:
        interview_uuid = UUID(interview_id)
        job_uuid = UUID(job_id) if job_id else None
        rebuild = bool(kwargs.get("rebuild"))
        asyncio.run(run_pipeline(interview_uuid, job_uuid, rebuild=rebuild))
    except Exception as exc:  # pragma: no cover - defensive logging
        logger.exception("Celery task failed for interview %s", interview_id)
        raise exc
