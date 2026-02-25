from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from app.api import deps
from app.core.rbac import Permission
from app.schemas import transcript as transcript_schema
from app.repositories.transcript import TranscriptRepository

router = APIRouter(prefix="")


@router.get("/interviews/{interview_id}/transcript", response_model=transcript_schema.TranscriptList)
async def list_transcript_segments(
    interview_id: UUID,
    speaker: Optional[str] = Query(None, max_length=16),
    search_query: Optional[str] = Query(None, alias="q"),
    t_from: Optional[float] = Query(None, alias="t_from"),
    t_to: Optional[float] = Query(None, alias="t_to"),
    min_conf: Optional[float] = Query(None, alias="min_conf"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    current_user=Depends(deps.require_permissions(Permission.transcript_read)),
    repository: TranscriptRepository = Depends(deps.get_transcript_repository),
) -> transcript_schema.TranscriptList:
    return await repository.list_segments(
        interview_id=interview_id,
        user_id=current_user.id,
        speaker=speaker,
        query=search_query,
        t_from=t_from,
        t_to=t_to,
        min_conf=min_conf,
        page=page,
        page_size=page_size,
    )


@router.get("/interviews/{interview_id}/transcript/export")
async def export_transcript(
    interview_id: UUID,
    format: str = Query(..., pattern="^(txt|json|vtt|srt)$"),
    current_user=Depends(deps.require_permissions(Permission.transcript_read)),
    repository: TranscriptRepository = Depends(deps.get_transcript_repository),
) -> Response:
    content_type, payload = await repository.export(
        interview_id=interview_id,
        user_id=current_user.id,
        format=format,
    )
    return Response(content=payload, media_type=content_type)
