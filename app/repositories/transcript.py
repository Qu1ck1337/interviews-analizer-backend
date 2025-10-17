from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Optional
from uuid import UUID, uuid5

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import models
from app.schemas import transcript as transcript_schema

SEGMENT_UUID_NAMESPACE = UUID("94a0ae9d-7f15-4a31-b348-5fec5f9c2c40")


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

        raw_segments = await self._load_segments(interview_id)
        normalized = [self._normalize_segment(interview_id, segment, idx) for idx, segment in enumerate(raw_segments)]

        filtered: list[dict[str, Any]] = []
        q_lower = query.lower() if query else None
        for segment in normalized:
            if speaker and segment["speaker"] != speaker:
                continue
            if q_lower and q_lower not in segment["text"].lower():
                continue
            if t_from is not None and segment["end"] < t_from:
                continue
            if t_to is not None and segment["start"] > t_to:
                continue
            if min_conf is not None:
                conf = segment["confidence"]
                if conf is None or conf < min_conf:
                    continue
            filtered.append(segment)

        total = len(filtered)
        offset = (page - 1) * page_size
        page_items = filtered[offset : offset + page_size]
        items = [
            transcript_schema.TranscriptSegment(
                id=UUID(segment["id"]),
                interview_id=interview_id,
                t_start=segment["start"],
                t_end=segment["end"],
                speaker=segment["speaker"],
                text=segment["text"],
                confidence=segment["confidence"],
            )
            for segment in page_items
        ]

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
        raw_segments = await self._load_segments(interview_id)
        normalized = [self._normalize_segment(interview_id, segment, idx) for idx, segment in enumerate(raw_segments)]
        segments = [
            transcript_schema.TranscriptSegment(
                id=UUID(segment["id"]),
                interview_id=interview_id,
                t_start=segment["start"],
                t_end=segment["end"],
                speaker=segment["speaker"],
                text=segment["text"],
                confidence=segment["confidence"],
            )
            for segment in normalized
        ]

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

    async def _load_segments(self, interview_id: UUID) -> list[dict[str, Any]]:
        transcript = await self.session.get(models.Transcript, interview_id)
        if not transcript or not transcript.segments:
            return []
        return sorted(
            transcript.segments,
            key=lambda item: float(item.get("start", 0) or 0),
        )

    async def _assert_access(self, interview_id: UUID, user_id: UUID) -> None:
        interview = await self.session.get(models.Interview, interview_id)
        if not interview or interview.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")

    def _normalize_segment(self, interview_id: UUID, data: dict[str, Any], index: int) -> dict[str, Any]:
        def to_float(value: Any) -> float:
            try:
                return float(value)
            except (TypeError, ValueError):
                return 0.0

        def to_optional_float(value: Any) -> float | None:
            try:
                return float(value)
            except (TypeError, ValueError):
                return None

        start = to_float(data.get("start"))
        end = to_float(data.get("end"))
        speaker = str(data.get("speaker") or "Unknown")
        text = str(data.get("text") or "")
        confidence = to_optional_float(data.get("confidence"))
        segment_id = str(data.get("id") or self._segment_uuid(interview_id, index, start, end, text))
        return {
            "id": segment_id,
            "start": start,
            "end": end,
            "speaker": speaker,
            "text": text,
            "confidence": confidence,
        }

    def _segment_uuid(self, interview_id: UUID, index: int, start: float, end: float, text: str) -> UUID:
        basis = f"{interview_id}:{index}:{start}:{end}:{text}"
        return uuid5(SEGMENT_UUID_NAMESPACE, basis)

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
