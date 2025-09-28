from __future__ import annotations

from uuid import UUID

from pydantic import Field

from app.schemas.base import APIModel


class APIError(APIModel):
    error: str
    code: str
    details: dict[str, object] = Field(default_factory=dict)
    request_id: UUID
