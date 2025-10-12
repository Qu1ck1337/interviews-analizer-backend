from __future__ import annotations

from typing import List, Optional
from uuid import UUID

from app.schemas.base import APIModel


class QAPair(APIModel):
    id: UUID
    interview_id: UUID
    question: str
    candidate_answer: str
    right_answer: str
    value: float
    topic: Optional[str] = None
    timecode: float


class QAPairList(APIModel):
    items: List[QAPair]
