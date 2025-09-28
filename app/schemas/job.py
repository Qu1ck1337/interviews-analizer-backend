from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from app.schemas.base import APIModel


class JobState(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    CANCELED = "CANCELED"


class Job(APIModel):
    id: UUID
    interview_id: UUID
    state: JobState
    current_step: Optional[str] = None
    progress: Optional[float] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    error: Optional[str] = None


class SSEProgressEvent(APIModel):
    job_id: UUID
    step: Optional[str] = None
    state: JobState
    progress: Optional[float] = None
    eta_sec: Optional[int] = None
    message: Optional[str] = None
