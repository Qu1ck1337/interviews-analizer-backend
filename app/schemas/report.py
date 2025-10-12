from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import Field, RootModel

from app.schemas.base import APIModel
from app.schemas.qa import QAPair


class ReportLink(APIModel):
    uri: str


class ReportJson(RootModel[Dict[str, Any]]):
    pass


class Mistake(APIModel):
    id: UUID
    interview_id: UUID
    title: str
    severity: str
    tags: List[str] = Field(default_factory=list)
    quote: str
    correction: str
    timecode: float


class MistakeList(APIModel):
    items: List[Mistake]


class Summary(APIModel):
    id: UUID
    interview_id: UUID
    strengths: List[str]
    gaps: List[str]
    dev_plan: List[str]
    qa_avg: Optional[float] = None
    weak_qas: List[QAPair] = Field(default_factory=list)
    critical_mistakes: List[Mistake] = Field(default_factory=list)
    created_at: datetime
