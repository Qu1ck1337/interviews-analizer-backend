from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Header, Query, status

from app.api import deps
from app.core.rbac import Permission
from app.schemas import interview as interview_schema
from app.schemas import job as job_schema
from app.repositories.interviews import InterviewsRepository

router = APIRouter(prefix="/interviews")


@router.get("", response_model=interview_schema.InterviewList)
async def list_interviews(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    status_filter: Optional[interview_schema.InterviewStatus] = Query(None, alias="status"),
    current_user=Depends(deps.require_permissions(Permission.interview_read)),
    repository: InterviewsRepository = Depends(deps.get_interviews_repository),
) -> interview_schema.InterviewList:
    return await repository.list_interviews(
        user_id=current_user.id,
        page=page,
        page_size=page_size,
        status=status_filter,
    )


@router.post("", response_model=interview_schema.InterviewCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_interview(
    payload: interview_schema.InterviewCreateRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    current_user=Depends(deps.require_permissions(Permission.interview_create)),
    repository: InterviewsRepository = Depends(deps.get_interviews_repository),
) -> interview_schema.InterviewCreateResponse:
    return await repository.create_interview(
        user_id=current_user.id,
        payload=payload,
        idempotency_key=idempotency_key,
    )


@router.get("/{interview_id}", response_model=interview_schema.InterviewWithLastJob)
async def get_interview(
    interview_id: UUID,
    current_user=Depends(deps.require_permissions(Permission.interview_read)),
    repository: InterviewsRepository = Depends(deps.get_interviews_repository),
) -> interview_schema.InterviewWithLastJob:
    return await repository.get_interview(interview_id=interview_id, user_id=current_user.id)


@router.get("/{interview_id}/media", response_model=interview_schema.InterviewMediaLink)
async def get_interview_media_link(
    interview_id: UUID,
    current_user=Depends(deps.require_permissions(Permission.interview_read)),
    repository: InterviewsRepository = Depends(deps.get_interviews_repository),
) -> interview_schema.InterviewMediaLink:
    return await repository.get_media_link(interview_id=interview_id, user_id=current_user.id)


@router.patch("/{interview_id}", response_model=interview_schema.Interview)
async def update_interview(
    interview_id: UUID,
    payload: interview_schema.InterviewUpdateRequest,
    current_user=Depends(deps.require_permissions(Permission.interview_update)),
    repository: InterviewsRepository = Depends(deps.get_interviews_repository),
) -> interview_schema.Interview:
    return await repository.update_interview(
        interview_id=interview_id,
        user_id=current_user.id,
        payload=payload,
    )


@router.delete("/{interview_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_interview(
    interview_id: UUID,
    current_user=Depends(deps.require_permissions(Permission.interview_delete)),
    repository: InterviewsRepository = Depends(deps.get_interviews_repository),
) -> None:
    await repository.delete_interview(interview_id=interview_id, user_id=current_user.id)


@router.post("/{interview_id}/rebuild", response_model=job_schema.Job, status_code=status.HTTP_202_ACCEPTED)
async def rebuild_interview(
    interview_id: UUID,
    payload: Optional[interview_schema.RebuildRequest] = Body(default=None),
    current_user=Depends(deps.require_permissions(Permission.interview_rebuild)),
    repository: InterviewsRepository = Depends(deps.get_interviews_repository),
) -> job_schema.Job:
    return await repository.rebuild_interview(
        interview_id=interview_id,
        user_id=current_user.id,
        payload=payload,
    )
