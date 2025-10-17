from __future__ import annotations

import asyncio
from dataclasses import dataclass
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select

from app.core.config import settings
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import models
from app.schemas import job as job_schema

TERMINAL_STATES = {
    job_schema.JobState.SUCCESS,
    job_schema.JobState.FAILED,
    job_schema.JobState.CANCELED,
}


@dataclass
class JobsRepository:
    session: AsyncSession

    async def latest_job(self, *, interview_id: UUID, user_id: UUID) -> job_schema.Job:
        job = await self._fetch_latest_job(interview_id, user_id)
        return job_schema.Job.model_validate(job, from_attributes=True)

    async def get_job(self, *, job_id: UUID, user_id: UUID) -> job_schema.Job:
        job = await self.session.get(models.Job, job_id)
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
        interview = await self.session.get(models.Interview, job.interview_id)
        if not interview or interview.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
        return job_schema.Job.model_validate(job, from_attributes=True)

    async def stream_progress(self, *, interview_id: UUID, user_id: UUID):
        job = await self._fetch_latest_job(interview_id, user_id)
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

        job_id = job.id

        async def generator():
            while True:
                job_instance = await self.session.get(
                    models.Job,
                    job_id,
                    populate_existing=True,
                )
                if not job_instance:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
                payload = job_schema.SSEProgressEvent(
                    job_id=job_instance.id,
                    step=job_instance.current_step,
                    state=job_instance.state,
                    progress=float(job_instance.progress) if job_instance.progress is not None else None,
                )
                yield self._format_event("progress", payload)
                if job_instance.state in TERMINAL_STATES:
                    done_payload = job_schema.SSEProgressEvent(
                        job_id=job_instance.id,
                        step=job_instance.current_step,
                        state=job_instance.state,
                        progress=float(job_instance.progress) if job_instance.progress is not None else None,
                    )
                    yield self._format_event("done", done_payload)
                    break
                await asyncio.sleep(max(1, settings.sse_keepalive_interval_sec))

        return generator()

    async def _fetch_latest_job(self, interview_id: UUID, user_id: UUID) -> models.Job:
        interview = await self.session.get(models.Interview, interview_id)
        if not interview or interview.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")
        stmt = (
            select(models.Job)
            .where(models.Job.interview_id == interview_id)
            .order_by(models.Job.created_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        job = result.scalar_one_or_none()
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
        return job

    def _format_event(self, event: str, payload: job_schema.SSEProgressEvent) -> str:
        return f"event: {event}\ndata: {payload.model_dump_json()}\n\n"
