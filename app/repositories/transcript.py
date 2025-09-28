from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import models
from app.schemas import transcript as transcript_schema


@dataclass
class TranscriptRepository:
    session: AsyncSession

    async def list_segments(
        self,
        *,
        interview_id: UUID,
        user_id: UUID,
        speaker: Optional[str],
        query: Optional[str],
        t_from: Optional[float],
        t_to: Optional[float],
        min_conf: Optional[float],
        page: int,
        page_size: int,
    ) -> transcript_schema.TranscriptList:
        await self._assert_access(interview_id, user_id)

        stmt = select(models.TranscriptSegment).where(models.TranscriptSegment.interview_id == interview_id)
        if speaker:
            stmt = stmt.where(models.TranscriptSegment.speaker == speaker)
        if query:
            stmt = stmt.where(models.TranscriptSegment.text.ilike(f"%{query}%"))
        if t_from is not None:
            stmt = stmt.where(models.TranscriptSegment.t_end >= t_from)
        if t_to is not None:
            stmt = stmt.where(models.TranscriptSegment.t_start <= t_to)
        if min_conf is not None:
            stmt = stmt.where(models.TranscriptSegment.confidence >= min_conf)

        count_stmt = stmt.with_only_columns(func.count()).order_by(None)
        total = int(await self.session.scalar(count_stmt) or 0)

        stmt = stmt.order_by(models.TranscriptSegment.t_start).offset((page - 1) * page_size).limit(page_size)
        result = await self.session.execute(stmt)
        segments = result.scalars().all()
        items = [transcript_schema.TranscriptSegment.model_validate(seg, from_attributes=True) for seg in segments]

        return transcript_schema.TranscriptList(
            items=items,
            count=total,
            page=page,
            page_size=page_size,
        )

    async def export(
        self,
        *,
        interview_id: UUID,
        user_id: UUID,
        format: str,
    ) -> tuple[str, bytes | str]:
        await self._assert_access(interview_id, user_id)
        stmt = (
            select(models.TranscriptSegment)
            .where(models.TranscriptSegment.interview_id == interview_id)
            .order_by(models.TranscriptSegment.t_start)
        )
        result = await self.session.execute(stmt)
        segments = [transcript_schema.TranscriptSegment.model_validate(seg, from_attributes=True) for seg in result.scalars().all()]

        if format == "json":
            payload = transcript_schema.TranscriptList(
                items=segments,
                count=len(segments),
                page=1,
                page_size=len(segments) or 1,
            ).model_dump_json()
            return "application/json", payload
        if format == "txt":
            text = "\n".join(f"[{seg.speaker}] {seg.text}" for seg in segments)
            return "text/plain", text
        if format == "srt":
            return "text/plain", self._to_srt(segments)
        if format == "vtt":
            return "text/vtt", self._to_vtt(segments)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported format")

    async def _assert_access(self, interview_id: UUID, user_id: UUID) -> None:
        interview = await self.session.get(models.Interview, interview_id)
        if not interview or interview.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")

    def _format_timestamp(self, seconds: float, for_vtt: bool = False) -> str:
        delta = timedelta(seconds=seconds)
        total_seconds = int(delta.total_seconds())
        hours, remainder = divmod(total_seconds, 3600)
        minutes, secs = divmod(remainder, 60)
        milliseconds = int((seconds - int(seconds)) * 1000)
        if for_vtt:
            return f"{hours:02}:{minutes:02}:{secs:02}.{milliseconds:03}"
        return f"{hours:02}:{minutes:02}:{secs:02},{milliseconds:03}"

    def _to_srt(self, segments: list[transcript_schema.TranscriptSegment]) -> str:
        lines: list[str] = []
        for idx, seg in enumerate(segments, start=1):
            lines.append(str(idx))
            lines.append(
                f"{self._format_timestamp(seg.t_start)} --> {self._format_timestamp(seg.t_end)}"
            )
            lines.append(seg.text)
            lines.append("")
        return "\n".join(lines)

    def _to_vtt(self, segments: list[transcript_schema.TranscriptSegment]) -> str:
        lines = ["WEBVTT", ""]
        for seg in segments:
            lines.append(
                f"{self._format_timestamp(seg.t_start, for_vtt=True)} --> {self._format_timestamp(seg.t_end, for_vtt=True)}"
            )
            lines.append(seg.text)
            lines.append("")
        return "\n".join(lines)
