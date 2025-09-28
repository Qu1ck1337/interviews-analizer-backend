from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import models
from app.integrations.broker import BrokerClient
from app.schemas import job as job_schema
from app.schemas import report as report_schema


@dataclass
class ReportsRepository:
    session: AsyncSession
    broker: BrokerClient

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

    async def regenerate_report(
        self,
        *,
        interview_id: UUID,
        user_id: UUID,
    ) -> job_schema.Job:
        interview = await self.session.get(models.Interview, interview_id)
        if not interview or interview.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")
        job = models.Job(
            interview_id=interview_id,
            state=job_schema.JobState.PENDING,
            current_step="compile_report",
            progress=0.0,
        )
        self.session.add(job)
        await self.session.flush()
        await self.session.commit()

        await self.broker.enqueue(
            "reports.generate",
            payload={"interview_id": str(interview_id), "job_id": str(job.id)},
        )

        return job_schema.Job.model_validate(job, from_attributes=True)
