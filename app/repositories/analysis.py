from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import models
from app.schemas import analysis as analysis_schema


@dataclass
class AnalysisRepository:
    session: AsyncSession

    async def get_analysis(self, *, interview_id: UUID, user_id: UUID) -> analysis_schema.AnalysisResponse:
        interview = await self.session.get(models.Interview, interview_id)
        if not interview or interview.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")

        issues_stmt = (
            select(models.AnalysisIssue)
            .where(models.AnalysisIssue.interview_id == interview_id)
            .order_by(models.AnalysisIssue.created_at.asc())
        )
        issues_result = await self.session.execute(issues_stmt)
        issues = [analysis_schema.AnalysisIssue.model_validate(issue, from_attributes=True) for issue in issues_result.scalars().all()]

        scores_stmt = select(models.Score).where(models.Score.interview_id == interview_id)
        scores_result = await self.session.execute(scores_stmt)
        scores = [analysis_schema.Score.model_validate(score, from_attributes=True) for score in scores_result.scalars().all()]

        summary_data = (interview.meta or {}).get(
            "analysis_summary",
            {
                "strengths": [],
                "gaps": [],
                "dev_plan": [],
            },
        )
        summary = analysis_schema.AnalysisSummary(**summary_data)

        return analysis_schema.AnalysisResponse(issues=issues, scores=scores, summary=summary)

    async def list_scores(
        self,
        *,
        interview_id: UUID,
        user_id: UUID,
        rubric_version: Optional[str],
    ) -> analysis_schema.ScoreList:
        interview = await self.session.get(models.Interview, interview_id)
        if not interview or interview.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")
        stmt = select(models.Score).where(models.Score.interview_id == interview_id)
        if rubric_version:
            stmt = stmt.where(models.Score.rubric_version == rubric_version)
        result = await self.session.execute(stmt)
        scores = [analysis_schema.Score.model_validate(score, from_attributes=True) for score in result.scalars().all()]
        return analysis_schema.ScoreList(items=scores)
