from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse, Response

from app.api import deps
from app.schemas import job as job_schema
from app.schemas import report as report_schema
from app.repositories.reports import ReportsRepository

router = APIRouter(prefix="")


@router.get("/interviews/{interview_id}/report")
async def get_report(
    interview_id: UUID,
    format: str = Query(..., pattern="^(pdf|md|json)$"),
    current_user=Depends(deps.get_current_user),
    repository: ReportsRepository = Depends(deps.get_reports_repository),
) -> Response:
    content_type, payload = await repository.get_report(
        interview_id=interview_id,
        user_id=current_user.id,
        format=format,
    )
    if isinstance(payload, report_schema.ReportLink):
        return JSONResponse(content=payload.model_dump())
    if isinstance(payload, report_schema.ReportJson):
        return JSONResponse(content=payload.model_dump().get("__root__", {}))
    if isinstance(payload, bytes):
        return Response(content=payload, media_type=content_type)
    return Response(content=str(payload), media_type=content_type)


@router.post("/interviews/{interview_id}/report/regenerate", response_model=job_schema.Job)
async def regenerate_report(
    interview_id: UUID,
    current_user=Depends(deps.get_current_user),
    repository: ReportsRepository = Depends(deps.get_reports_repository),
) -> job_schema.Job:
    return await repository.regenerate_report(interview_id=interview_id, user_id=current_user.id)
