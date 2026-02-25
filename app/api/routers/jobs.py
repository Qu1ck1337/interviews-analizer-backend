from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Path
from sse_starlette.sse import EventSourceResponse

from app.api import deps
from app.core.rbac import Permission
from app.schemas import job as job_schema
from app.repositories.jobs import JobsRepository

router = APIRouter(prefix="")


@router.get("/interviews/{interview_id}/jobs/latest", response_model=job_schema.Job)
async def get_latest_job(
    interview_id: UUID = Path(..., example="00000000-0000-0000-0000-000000000000"),
    current_user=Depends(deps.require_permissions(Permission.job_read)),
    repository: JobsRepository = Depends(deps.get_jobs_repository),
) -> job_schema.Job:
    return await repository.latest_job(interview_id=interview_id, user_id=current_user.id)


@router.get("/jobs/{job_id}", response_model=job_schema.Job)
async def get_job(
    job_id: UUID,
    current_user=Depends(deps.require_permissions(Permission.job_read)),
    repository: JobsRepository = Depends(deps.get_jobs_repository),
) -> job_schema.Job:
    return await repository.get_job(job_id=job_id, user_id=current_user.id)


progress_stream_response = {
    "description": "Server-Sent Events stream with periodic job progress updates.",
    "content": {
        "text/event-stream": {
            "schema": {
                "type": "object",
                "properties": {
                    "job_id": {"type": "string", "format": "uuid"},
                    "step": {"type": "string", "nullable": True},
                    "state": {
                        "type": "string",
                        "enum": [state.value for state in job_schema.JobState],
                    },
                    "progress": {"type": "number", "format": "float", "nullable": True},
                    "eta_sec": {"type": "integer", "nullable": True},
                    "message": {"type": "string", "nullable": True},
                },
                "required": ["job_id", "state"],
                "additionalProperties": False,
                "description": "Payload sent as JSON string in the SSE `data:` field.",
            },
            "examples": {
                "update": {
                    "summary": "Progress update",
                    "value": "event: progress\\ndata: {\\n  \"job_id\": \"00000000-0000-0000-0000-000000000000\",\\n  \"step\": \"analysis\",\\n  \"state\": \"RUNNING\",\\n  \"progress\": 42.0\\n}\\n\\n",
                }
            },
        }
    },
}


@router.get(
    "/interviews/{interview_id}/progress",
    response_class=EventSourceResponse,
    responses={200: progress_stream_response},
)
async def stream_progress(
    interview_id: UUID = Path(..., example="00000000-0000-0000-0000-000000000000"),
    current_user=Depends(deps.require_permissions(Permission.job_read)),
    repository: JobsRepository = Depends(deps.get_jobs_repository),
) -> EventSourceResponse:
    stream = await repository.stream_progress(interview_id=interview_id, user_id=current_user.id)
    return EventSourceResponse(stream)
