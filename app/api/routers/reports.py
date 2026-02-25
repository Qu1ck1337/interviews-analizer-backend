from __future__ import annotations

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse, Response

from app.api import deps
from app.core.rbac import Permission
from app.schemas import report as report_schema
from app.repositories.reports import ReportsRepository

router = APIRouter(prefix="")


@router.get("/interviews/{interview_id}/report")
async def get_report(
    interview_id: UUID,
    format: Literal["md", "json"] = Query(...),
    current_user=Depends(deps.require_permissions(Permission.report_read)),
    repository: ReportsRepository = Depends(deps.get_reports_repository),
) -> Response:
    format_value = str(format)
    content_type, payload = await repository.get_report(
        interview_id=interview_id,
        user_id=current_user.id,
        format=format_value,
    )
    if isinstance(payload, report_schema.ReportLink):
        return JSONResponse(content=payload.model_dump())
    if isinstance(payload, report_schema.ReportJson):
        return JSONResponse(content=payload.root)
    if isinstance(payload, bytes):
        return Response(content=payload, media_type=content_type)
    return Response(content=str(payload), media_type=content_type)


@router.get("/interviews/{interview_id}/mistakes", response_model=report_schema.MistakeList)
async def list_mistakes(
    interview_id: UUID,
    current_user=Depends(deps.require_permissions(Permission.report_read)),
    repository: ReportsRepository = Depends(deps.get_reports_repository),
) -> report_schema.MistakeList:
    return await repository.list_mistakes(interview_id=interview_id, user_id=current_user.id)


@router.get("/interviews/{interview_id}/summary", response_model=report_schema.Summary)
async def get_summary(
    interview_id: UUID,
    current_user=Depends(deps.require_permissions(Permission.report_read)),
    repository: ReportsRepository = Depends(deps.get_reports_repository),
) -> report_schema.Summary:
    return await repository.get_summary(interview_id=interview_id, user_id=current_user.id)
