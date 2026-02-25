from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends

from app.api import deps
from app.core.rbac import Permission
from app.schemas import qa as qa_schema
from app.repositories.qa import QARepository

router = APIRouter(prefix="")


@router.get("/interviews/{interview_id}/qa", response_model=qa_schema.QAPairList)
async def list_qa_pairs(
    interview_id: UUID,
    current_user=Depends(deps.require_permissions(Permission.qa_read)),
    repository: QARepository = Depends(deps.get_qa_repository),
) -> qa_schema.QAPairList:
    return await repository.list_pairs(interview_id=interview_id, user_id=current_user.id)
