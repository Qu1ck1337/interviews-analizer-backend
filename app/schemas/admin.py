from __future__ import annotations

from datetime import datetime
from typing import List
from uuid import UUID

from app.schemas.base import APIModel


class ModelRun(APIModel):
    id: UUID
    interview_id: UUID
    provider: str
    model: str
    prompt_hash: str
    cost: float
    tokens_in: int
    tokens_out: int
    started_at: datetime


class ModelRunList(APIModel):
    items: List[ModelRun]
