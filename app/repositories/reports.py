from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple
from uuid import UUID, uuid5

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import models
from app.schemas import report as report_schema

MISTAKE_UUID_NAMESPACE = UUID("9cce7c90-2cbd-4ed1-8660-0fba27c0a048")


@dataclass
class ReportsRepository:
    session: AsyncSession

    async def get_report(
        self,
        *,
        interview_id: UUID,
        user_id: UUID,
        format: str,
    ) -> Tuple[str, bytes | str | report_schema.ReportLink | report_schema.ReportJson]:
        interview = await self.session.get(models.Interview, interview_id)
        if not interview or interview.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")
        stmt = (
            select(models.Report)
            .where(models.Report.interview_id == interview_id, models.Report.format == format)
            .order_by(models.Report.updated_at.desc().nullslast(), models.Report.created_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        report = result.scalar_one_or_none()
        if not report:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")

        if format == "pdf":
            if report.content_blob:
                return "application/pdf", report.content_blob
            if report.uri:
                return "application/json", report_schema.ReportLink(uri=report.uri)
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report content unavailable")
        if format == "md":
            if report.content_text:
                return "text/markdown", report.content_text
            if report.uri:
                return "application/json", report_schema.ReportLink(uri=report.uri)
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report content unavailable")
        if format == "json":
            if report.content_text:
                return "application/json", report_schema.ReportJson.model_validate_json(report.content_text)
            if report.uri:
                return "application/json", report_schema.ReportLink(uri=report.uri)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report content unavailable")

    async def list_mistakes(
        self,
        *,
        interview_id: UUID,
        user_id: UUID,
    ) -> report_schema.MistakeList:
        interview = await self.session.get(models.Interview, interview_id)
        if not interview or interview.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")
        bundle = await self.session.get(models.MistakeBundle, interview_id)
        if not bundle or not bundle.items:
            return report_schema.MistakeList(items=[])

        def _item_sort(payload: dict[str, object]) -> float:
            try:
                return float(payload.get("timecode") or 0.0)
            except (TypeError, ValueError):
                return 0.0

        items: list[report_schema.Mistake] = []
        for entry in sorted(bundle.items, key=_item_sort):
            items.append(
                report_schema.Mistake(
                    id=self._resolve_mistake_id(interview_id, entry),
                    interview_id=interview_id,
                    title=str(entry.get("title") or ""),
                    severity=str(entry.get("severity") or "med").lower(),
                    tags=list(entry.get("tags") or []),
                    quote=str(entry.get("quote") or ""),
                    correction=str(entry.get("correction") or ""),
                    timecode=float(entry.get("timecode") or 0.0),
                )
            )
        return report_schema.MistakeList(items=items)

    def _resolve_mistake_id(self, interview_id: UUID, payload: dict[str, object]) -> UUID:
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
                str(payload.get("title") or ""),
                str(payload.get("timestamp") or ""),
                str(payload.get("quote") or ""),
            ]
        )
        return uuid5(MISTAKE_UUID_NAMESPACE, basis)

    async def get_summary(
        self,
        *,
        interview_id: UUID,
        user_id: UUID,
    ) -> report_schema.Summary:
        interview = await self.session.get(models.Interview, interview_id)
        if not interview or interview.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")
        stmt = select(models.Summary).where(models.Summary.interview_id == interview_id)
        result = await self.session.execute(stmt)
        summary = result.scalar_one_or_none()
        if not summary:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Summary not found")
        return report_schema.Summary.model_validate(summary, from_attributes=True)
