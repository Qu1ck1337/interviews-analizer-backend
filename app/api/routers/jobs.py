from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from sse_starlette.sse import EventSourceResponse

from app.api import deps
from app.schemas import job as job_schema
from app.repositories.jobs import JobsRepository

router = APIRouter(prefix="")


@router.get("/interviews/{interview_id}/jobs/latest", response_model=job_schema.Job)
async def get_latest_job(
    interview_id: UUID,
    current_user=Depends(deps.get_current_user),
    repository: JobsRepository = Depends(deps.get_jobs_repository),
) -> job_schema.Job:
    return await repository.latest_job(interview_id=interview_id, user_id=current_user.id)


@router.get("/jobs/{job_id}", response_model=job_schema.Job)
async def get_job(
    job_id: UUID,
    current_user=Depends(deps.get_current_user),
    repository: JobsRepository = Depends(deps.get_jobs_repository),
) -> job_schema.Job:
    return await repository.get_job(job_id=job_id, user_id=current_user.id)


@router.get("/interviews/{interview_id}/progress")
async def stream_progress(
    interview_id: UUID,
    current_user=Depends(deps.get_current_user),
    repository: JobsRepository = Depends(deps.get_jobs_repository),
) -> EventSourceResponse:
    stream = await repository.stream_progress(interview_id=interview_id, user_id=current_user.id)
    return EventSourceResponse(stream)
