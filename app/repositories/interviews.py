from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Optional
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import Select, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db import models
from app.integrations.broker import BrokerClient
from app.integrations.storage import StorageClient
from app.schemas import interview as interview_schema
from app.schemas import job as job_schema

ACTIVE_JOB_STATES = {
    job_schema.JobState.PENDING,
    job_schema.JobState.RUNNING,
}


@dataclass
class InterviewsRepository:
    session: AsyncSession
    broker: BrokerClient
    storage: StorageClient

    async def list_interviews(
        self,
        *,
        user_id: UUID,
        page: int,
        page_size: int,
        status: Optional[interview_schema.InterviewStatus] = None,
    ) -> interview_schema.InterviewList:
        stmt: Select[tuple[models.Interview]] = select(models.Interview).where(models.Interview.user_id == user_id)
        if status:
            stmt = stmt.where(models.Interview.status == status)
        stmt = stmt.order_by(models.Interview.created_at.desc()).offset((page - 1) * page_size).limit(page_size)

        result = await self.session.execute(stmt)
        interviews = result.scalars().all()

        count_stmt = select(func.count()).select_from(models.Interview).where(models.Interview.user_id == user_id)
        if status:
            count_stmt = count_stmt.where(models.Interview.status == status)
        total = int(await self.session.scalar(count_stmt) or 0)

        return interview_schema.InterviewList(
            items=[interview_schema.Interview.model_validate(interview, from_attributes=True) for interview in interviews],
            total=total,
            page=page,
            page_size=page_size,
        )

    async def create_interview(
        self,
        *,
        user_id: UUID,
        payload: interview_schema.InterviewCreateRequest,
        idempotency_key: str | None = None,
    ) -> interview_schema.InterviewCreateResponse:
        payload_hash = self._hash_payload(payload)
        if idempotency_key:
            cached = await self._get_idempotent_response(user_id, idempotency_key, payload_hash)
            if cached:
                return cached

        media_uri = f"s3://{settings.storage_bucket}/{payload.media_key}"
        interview = models.Interview(
            user_id=user_id,
            title=payload.title,
            media_uri=media_uri,
            duration_sec=None,
            lang=payload.lang,
            status=interview_schema.InterviewStatus.processing,
            model=payload.model,
            vad=payload.vad,
            priority=payload.priority,
        )
        job = models.Job(
            interview=interview,
            state=job_schema.JobState.PENDING,
            current_step="probe_media",
            progress=0.0,
        )
        self.session.add(interview)
        self.session.add(job)
        try:
            await self.session.flush()
            await self.session.refresh(interview)
            await self.session.refresh(job)
        except IntegrityError as exc:  # pragma: no cover
            await self.session.rollback()
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Failed to create interview") from exc

        response = interview_schema.InterviewCreateResponse(
            interview=interview_schema.Interview.model_validate(interview, from_attributes=True),
            job=job_schema.Job.model_validate(job, from_attributes=True),
        )

        if idempotency_key:
            await self._store_idempotency_response(
                user_id=user_id,
                key=idempotency_key,
                response=response,
                payload_hash=payload_hash,
            )

        await self.session.commit()

        await self.broker.enqueue(
            "interviews.process",
            payload={"interview_id": str(interview.id), "job_id": str(job.id)},
        )

        return response

    async def get_interview(
        self, *, interview_id: UUID, user_id: UUID
    ) -> interview_schema.InterviewWithLastJob:
        interview = await self.session.get(models.Interview, interview_id)
        if not interview or interview.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")

        job_stmt = (
            select(models.Job)
            .where(models.Job.interview_id == interview_id)
            .order_by(models.Job.created_at.desc())
            .limit(1)
        )
        job_result = await self.session.execute(job_stmt)
        last_job = job_result.scalar_one_or_none()
        return interview_schema.InterviewWithLastJob(
            interview=interview_schema.Interview.model_validate(interview, from_attributes=True),
            last_job=job_schema.Job.model_validate(last_job, from_attributes=True) if last_job else None,
        )

    async def get_media_link(
        self,
        *,
        interview_id: UUID,
        user_id: UUID,
    ) -> interview_schema.InterviewMediaLink:
        interview = await self.session.get(models.Interview, interview_id)
        if not interview or interview.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")

        scheme, value = self._parse_media_uri(interview.media_uri)
        if scheme == "http":
            return interview_schema.InterviewMediaLink(url=value, expires_in_sec=None)

        if scheme == "s3":
            presigned = await self.storage.presign_get_object(key=value)
            return interview_schema.InterviewMediaLink(url=presigned.url, expires_in_sec=presigned.expires_in_sec)

        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported media source")

    async def update_interview(
        self,
        *,
        interview_id: UUID,
        user_id: UUID,
        payload: interview_schema.InterviewUpdateRequest,
    ) -> interview_schema.Interview:
        interview = await self.session.get(models.Interview, interview_id)
        if not interview or interview.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")
        interview.title = payload.title
        await self.session.commit()
        await self.session.refresh(interview)
        return interview_schema.Interview.model_validate(interview, from_attributes=True)

    async def delete_interview(self, *, interview_id: UUID, user_id: UUID) -> None:
        interview = await self.session.get(models.Interview, interview_id)
        if not interview or interview.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")
        await self.session.delete(interview)
        await self.session.commit()

    async def rebuild_interview(
        self,
        *,
        interview_id: UUID,
        user_id: UUID,
        payload: Optional[interview_schema.RebuildRequest],
    ) -> job_schema.Job:
        interview = await self.session.get(models.Interview, interview_id)
        if not interview or interview.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")

        await self._assert_no_active_job(interview_id)

        if payload:
            if payload.lang:
                interview.lang = payload.lang
            if payload.model:
                interview.model = payload.model
            if payload.flags:
                interview.meta = {**(interview.meta or {}), "flags": payload.flags}
        interview.status = interview_schema.InterviewStatus.processing

        job = models.Job(
            interview_id=interview_id,
            state=job_schema.JobState.PENDING,
            current_step="probe_media",
            progress=0.0,
        )
        self.session.add(job)
        await self.session.flush()
        await self.session.refresh(job)
        await self.session.commit()

        await self.broker.enqueue(
            "interviews.process",
            payload={"interview_id": str(interview_id), "job_id": str(job.id), "rebuild": True},
        )

        return job_schema.Job.model_validate(job, from_attributes=True)

    async def latest_job(self, *, interview_id: UUID, user_id: UUID) -> job_schema.Job:
        interview = await self.session.get(models.Interview, interview_id)
        if not interview or interview.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interview not found")
        stmt = (
            select(models.Job)
            .where(models.Job.interview_id == interview_id)
            .order_by(models.Job.created_at.desc())
            .limit(1)
        )
        result = await self.session.execute(stmt)
        job = result.scalar_one_or_none()
        if not job:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
        return job_schema.Job.model_validate(job, from_attributes=True)

    async def _get_idempotent_response(
        self, user_id: UUID, key: str, payload_hash: str
    ) -> interview_schema.InterviewCreateResponse | None:
        stmt = select(models.IdempotencyKey).where(
            models.IdempotencyKey.user_id == user_id,
            models.IdempotencyKey.key == key,
        )
        result = await self.session.execute(stmt)
        record = result.scalar_one_or_none()
        if record and record.response_payload:
            if record.request_hash != payload_hash:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Idempotency key conflict")
            data = json.loads(record.response_payload)
            return interview_schema.InterviewCreateResponse.model_validate(data)
        return None

    async def _store_idempotency_response(
        self,
        *,
        user_id: UUID,
        key: str,
        payload_hash: str,
        response: interview_schema.InterviewCreateResponse,
    ) -> None:
        record = models.IdempotencyKey(
            user_id=user_id,
            key=key,
            request_hash=payload_hash,
            response_payload=response.model_dump_json(),
        )
        self.session.add(record)

    def _parse_media_uri(self, media_uri: str) -> tuple[str, str]:
        if not media_uri:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media not found")
        if media_uri.startswith("s3://"):
            _, _, remainder = media_uri.partition("s3://")
            bucket, _, key = remainder.partition("/")
            if not key:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media not found")
            if bucket and settings.storage_bucket and bucket != settings.storage_bucket:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid media bucket")
            return "s3", key
        if media_uri.startswith("http://") or media_uri.startswith("https://"):
            return "http", media_uri
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported media URI scheme")

    def _hash_payload(self, payload: interview_schema.InterviewCreateRequest) -> str:
        data = payload.model_dump()
        return json.dumps(data, sort_keys=True, separators=(",", ":"))

    async def _assert_no_active_job(self, interview_id: UUID) -> None:
        stmt = (
            select(models.Job.id)
            .where(
                models.Job.interview_id == interview_id,
                models.Job.state.in_(ACTIVE_JOB_STATES),
            )
            .limit(1)
        )
        result = await self.session.execute(stmt)
        if result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Interview is already being processed",
            )
