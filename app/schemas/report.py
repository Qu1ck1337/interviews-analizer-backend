from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional, Union
from uuid import UUID

from pydantic import Field, RootModel

from app.schemas.base import APIModel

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


class SummaryWeakQA(APIModel):
    timestamp: Union[str, float, None] = None
    topic: Optional[str] = None
    score: Optional[float] = None
    question: str = ""
    verdict: Optional[str] = None
    improve: Optional[Union[str, List[str]]] = None
    missing: Optional[Union[str, List[str]]] = None


class SummaryCriticalMistake(APIModel):
    timestamp: Union[str, float, None] = None
    type: str = ""
    quote: Optional[str] = None
    explanation: Optional[str] = None
    correction: Optional[str] = None


class Summary(APIModel):
    id: UUID
    interview_id: UUID
    strengths: List[str]
    gaps: List[str]
    dev_plan: List[str]
    qa_avg: Optional[float] = None
    weak_qas: List[SummaryWeakQA] = Field(default_factory=list)
    critical_mistakes: List[SummaryCriticalMistake] = Field(default_factory=list)
    created_at: datetime
