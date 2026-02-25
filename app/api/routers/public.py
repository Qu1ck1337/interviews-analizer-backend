from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api import deps
from app.repositories.learning_resources import LearningResourcesRepository
from app.schemas.public import LearningResourcesResponse

router = APIRouter(prefix="/public", tags=["Public"])


@router.get("/learning-resources", response_model=LearningResourcesResponse)
async def get_learning_resources(
    topic: str = Query(..., min_length=2, max_length=100),
    limit: int = Query(5, ge=1, le=10),
    repository: LearningResourcesRepository = Depends(deps.get_learning_resources_repository),
) -> LearningResourcesResponse:
    return await repository.fetch_resources(topic=topic, limit=limit)


@router.get("/deprecated-resources")
async def deprecated_resources() -> dict[str, str]:
    raise HTTPException(
        status_code=status.HTTP_410_GONE,
        detail="This endpoint has been permanently removed. Use /v1/public/learning-resources.",
    )
