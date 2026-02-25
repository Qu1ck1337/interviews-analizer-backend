from __future__ import annotations

from dataclasses import dataclass

from app.integrations.learning_resources import (
    ExternalApiRateLimitError,
    LearningResourcesClient,
)
from app.schemas.public import LearningResource, LearningResourcesResponse

FALLBACK_RESOURCES: dict[str, list[LearningResource]] = {
    "python": [
        LearningResource(
            title="Official Python Tutorial",
            url="https://docs.python.org/3/tutorial/",
            summary="Core language concepts and standard tooling.",
            source="fallback",
            tags=["python", "fundamentals"],
        ),
        LearningResource(
            title="FastAPI Documentation",
            url="https://fastapi.tiangolo.com/",
            summary="Practical backend patterns for APIs in Python.",
            source="fallback",
            tags=["python", "fastapi"],
        ),
    ],
    "sql": [
        LearningResource(
            title="PostgreSQL Documentation",
            url="https://www.postgresql.org/docs/",
            summary="Reference for SQL syntax and execution behavior.",
            source="fallback",
            tags=["sql", "postgresql"],
        )
    ],
    "default": [
        LearningResource(
            title="System Design Primer",
            url="https://github.com/donnemartin/system-design-primer",
            summary="Structured checklists and interview-oriented design examples.",
            source="fallback",
            tags=["system-design", "interview"],
        ),
        LearningResource(
            title="LeetCode Interview Guide",
            url="https://leetcode.com/explore/interview/card/",
            summary="Topic-based drills for coding interview preparation.",
            source="fallback",
            tags=["algorithms", "practice"],
        ),
    ],
}


@dataclass
class LearningResourcesRepository:
    client: LearningResourcesClient

    async def fetch_resources(self, *, topic: str, limit: int = 5) -> LearningResourcesResponse:
        normalized_topic = topic.strip().lower()
        if len(normalized_topic) < 2:
            return LearningResourcesResponse(
                topic=normalized_topic,
                items=[],
                degraded=False,
                message="Type at least 2 characters to search learning resources.",
            )

        try:
            payload = await self.client.fetch(topic=normalized_topic, limit=limit)
            items = [LearningResource.model_validate(item) for item in payload]
            if items:
                return LearningResourcesResponse(topic=normalized_topic, items=items)
        except ExternalApiRateLimitError:
            return LearningResourcesResponse(
                topic=normalized_topic,
                items=self._fallback(normalized_topic, limit=limit),
                degraded=True,
                message="Rate limit reached. Showing fallback resources.",
            )
        except Exception:
            return LearningResourcesResponse(
                topic=normalized_topic,
                items=self._fallback(normalized_topic, limit=limit),
                degraded=True,
                message="External API is temporarily unavailable. Showing fallback resources.",
            )

        fallback = self._fallback(normalized_topic, limit=limit)
        message = None if fallback else "No resources found for this topic yet."
        return LearningResourcesResponse(
            topic=normalized_topic,
            items=fallback,
            degraded=True if fallback else False,
            message=message,
        )

    def _fallback(self, topic: str, *, limit: int) -> list[LearningResource]:
        key = "default"
        if "python" in topic:
            key = "python"
        elif "sql" in topic:
            key = "sql"
        return FALLBACK_RESOURCES.get(key, FALLBACK_RESOURCES["default"])[:limit]
