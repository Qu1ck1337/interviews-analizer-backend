from __future__ import annotations

from typing import List, Optional
from uuid import UUID

from app.schemas.base import APIModel


class TranscriptSegment(APIModel):
    id: UUID
    interview_id: UUID
    t_start: float
    t_end: float
    speaker: str
    text: str
    confidence: Optional[float] = None


class TranscriptList(APIModel):
    items: List[TranscriptSegment]
    count: int
    page: int
    page_size: int
