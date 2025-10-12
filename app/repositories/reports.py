from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import models
from app.schemas import report as report_schema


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
        stmt = (
            select(models.Mistake)
            .where(models.Mistake.interview_id == interview_id)
            .order_by(models.Mistake.timecode.asc())
        )
        result = await self.session.execute(stmt)
        items = [report_schema.Mistake.model_validate(obj, from_attributes=True) for obj in result.scalars().all()]
        return report_schema.MistakeList(items=items)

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
