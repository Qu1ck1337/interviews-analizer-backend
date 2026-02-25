from __future__ import annotations

from pydantic import Field

from app.schemas.base import APIModel


class LearningResource(APIModel):
    title: str
    url: str
    summary: str
    source: str
    tags: list[str] = Field(default_factory=list)


class LearningResourcesResponse(APIModel):
    topic: str
    items: list[LearningResource] = Field(default_factory=list)
    degraded: bool = False
    message: str | None = None
