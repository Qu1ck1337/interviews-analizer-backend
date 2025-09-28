from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import models
from app.schemas import qa as qa_schema


@dataclass
class QARepository:
    session: AsyncSession

    async def list_pairs(self, *, interview_id: UUID, user_id: UUID) -> qa_schema.QAPairList:
        await self._assert_access(interview_id, user_id)
        stmt = (
            select(models.QAPair)
            .where(models.QAPair.interview_id == interview_id)
            .order_by(models.QAPair.created_at.asc())
        )
        result = await self.session.execute(stmt)
        items = [qa_schema.QAPair.model_validate(pair, from_attributes=True) for pair in result.scalars().all()]
        return qa_schema.QAPairList(items=items)

    async def get_pair(
        self,
        *,
        interview_id: UUID,
        qa_id: UUID,
        user_id: UUID,
    ) -> qa_schema.QAPair:
        await self._assert_access(interview_id, user_id)
        pair = await self.session.get(models.QAPair, qa_id)
        if not pair or pair.interview_id != interview_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="QA pair not found")
        return qa_schema.QAPair.model_validate(pair, from_attributes=True)

    async def _assert_access(self, interview_id: UUID, user_id: UUID) -> None:
        interview = await self.session.get(models.Interview, interview_id)
        if not interview or interview.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")
