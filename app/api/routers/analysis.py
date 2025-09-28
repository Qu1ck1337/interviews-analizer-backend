from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.api import deps
from app.schemas import analysis as analysis_schema
from app.repositories.analysis import AnalysisRepository

router = APIRouter(prefix="")


@router.get("/interviews/{interview_id}/analysis", response_model=analysis_schema.AnalysisResponse)
async def get_analysis(
    interview_id: UUID,
    current_user=Depends(deps.get_current_user),
    repository: AnalysisRepository = Depends(deps.get_analysis_repository),
) -> analysis_schema.AnalysisResponse:
    return await repository.get_analysis(interview_id=interview_id, user_id=current_user.id)


@router.get("/interviews/{interview_id}/scores", response_model=analysis_schema.ScoreList)
async def list_scores(
    interview_id: UUID,
    rubric_version: Optional[str] = Query(None),
    current_user=Depends(deps.get_current_user),
    repository: AnalysisRepository = Depends(deps.get_analysis_repository),
) -> analysis_schema.ScoreList:
    return await repository.list_scores(
        interview_id=interview_id,
        user_id=current_user.id,
        rubric_version=rubric_version,
    )
