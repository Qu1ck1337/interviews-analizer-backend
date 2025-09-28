from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends

from app.api import deps
from app.schemas import qa as qa_schema
from app.repositories.qa import QARepository

router = APIRouter(prefix="")


@router.get("/interviews/{interview_id}/qa", response_model=qa_schema.QAPairList)
async def list_qa_pairs(
    interview_id: UUID,
    current_user=Depends(deps.get_current_user),
    repository: QARepository = Depends(deps.get_qa_repository),
) -> qa_schema.QAPairList:
    return await repository.list_pairs(interview_id=interview_id, user_id=current_user.id)


@router.get("/interviews/{interview_id}/qa/{qa_id}", response_model=qa_schema.QAPair)
async def get_qa_pair(
    interview_id: UUID,
    qa_id: UUID,
    current_user=Depends(deps.get_current_user),
    repository: QARepository = Depends(deps.get_qa_repository),
) -> qa_schema.QAPair:
    return await repository.get_pair(
        interview_id=interview_id,
        qa_id=qa_id,
        user_id=current_user.id,
    )
