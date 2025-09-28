from __future__ import annotations

from typing import List, Optional
from uuid import UUID

from app.schemas.base import APIModel


class QAPair(APIModel):
    id: UUID
    interview_id: UUID
    question_seg_id: UUID
    answer_seg_ids: List[UUID]
    topic: Optional[str] = None


class QAPairList(APIModel):
    items: List[QAPair]
