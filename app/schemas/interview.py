from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import Field

from app.schemas.base import APIModel, Paginated
from app.schemas.job import Job


class InterviewStatus(str, Enum):
    created = "created"
    processing = "processing"
    ready = "ready"
    failed = "failed"


class Interview(APIModel):
    id: UUID
    user_id: UUID
    title: Optional[str] = None
    media_uri: str
    duration_sec: Optional[int] = None
    lang: str
    status: InterviewStatus
    created_at: datetime


class InterviewList(Paginated[Interview]):
    items: list[Interview]


class InterviewCreateRequest(APIModel):
    media_key: str
    title: Optional[str] = None
    lang: str = Field(default="auto")
    model: str | None = Field(default="large-v3")
    vad: bool = Field(default=True)
    priority: str = Field(default="standard")


class InterviewUpdateRequest(APIModel):
    title: str | None = Field(...)


class InterviewCreateResponse(APIModel):
    interview: Interview
    job: Job


class InterviewWithLastJob(APIModel):
    interview: Interview
    last_job: Job | None = None


class RebuildRequest(APIModel):
    lang: Optional[str] = None
    model: Optional[str] = None
    flags: dict[str, bool] | None = None


class InterviewMediaLink(APIModel):
    url: str
    expires_in_sec: int | None = None
