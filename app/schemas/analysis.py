from __future__ import annotations

from typing import List, Optional
from uuid import UUID

from app.schemas.base import APIModel


class AnalysisIssue(APIModel):
    id: UUID
    interview_id: UUID
    qa_id: Optional[UUID] = None
    severity: str
    type: str
    quote: str
    correction: str
    rationale: str


class Score(APIModel):
    id: UUID
    interview_id: UUID
    dimension: str
    value: float
    rubric_version: Optional[str] = None


class ScoreList(APIModel):
    items: List[Score]


class AnalysisSummary(APIModel):
    strengths: List[str]
    gaps: List[str]
    dev_plan: List[str]


class AnalysisResponse(APIModel):
    issues: List[AnalysisIssue]
    scores: List[Score]
    summary: AnalysisSummary


__all__ = ["AnalysisIssue", "Score", "ScoreList", "AnalysisSummary", "AnalysisResponse"]
