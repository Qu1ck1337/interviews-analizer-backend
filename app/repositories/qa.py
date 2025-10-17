from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid5

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import models
from app.schemas import qa as qa_schema

QA_UUID_NAMESPACE = UUID("2eebd494-e1f8-4d7c-aafd-92a0d0fb90c1")


@dataclass
class QARepository:
    session: AsyncSession

    async def list_pairs(self, *, interview_id: UUID, user_id: UUID) -> qa_schema.QAPairList:
        await self._assert_access(interview_id, user_id)
        bundle = await self.session.get(models.QABundle, interview_id)
        if not bundle or not bundle.items:
            return qa_schema.QAPairList(items=[])

        pairs: list[qa_schema.QAPair] = []
        for entry in self._ordered_items(bundle.items):
            pairs.append(self._build_pair(interview_id, entry))
        return qa_schema.QAPairList(items=pairs)

    async def _assert_access(self, interview_id: UUID, user_id: UUID) -> None:
        interview = await self.session.get(models.Interview, interview_id)
        if not interview or interview.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")

    def _ordered_items(self, items: list[dict[str, object]]) -> list[dict[str, object]]:
        def sorter(payload: dict[str, object]) -> float:
            try:
                return float(payload.get("timecode") or 0.0)
            except (TypeError, ValueError):
                return 0.0

        return sorted(items, key=sorter)

    def _build_pair(
        self,
        interview_id: UUID,
        payload: dict[str, object],
        resolved_id: UUID | None = None,
    ) -> qa_schema.QAPair:
        pair_id = resolved_id or self._resolve_pair_id(interview_id, payload)
        return qa_schema.QAPair(
            id=pair_id,
            interview_id=interview_id,
            question=str(payload.get("question") or ""),
            candidate_answer=str(payload.get("candidate_answer") or ""),
            right_answer=str(payload.get("right_answer") or ""),
            value=float(payload.get("value") or 0.0),
            topic=payload.get("topic"),
            timecode=float(payload.get("timecode") or 0.0),
        )

    def _resolve_pair_id(self, interview_id: UUID, payload: dict[str, object]) -> UUID:
        raw_id = payload.get("id")
        if isinstance(raw_id, UUID):
            return raw_id
        if isinstance(raw_id, str):
            try:
                return UUID(raw_id)
            except ValueError:
                pass
        basis = "::".join(
            [
                str(interview_id),
                str(payload.get("question") or ""),
                str(payload.get("timestamp") or ""),
            ]
        )
        return uuid5(QA_UUID_NAMESPACE, basis)
