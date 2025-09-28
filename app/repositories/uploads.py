from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.integrations.storage import StorageClient
from app.schemas import upload as upload_schema


@dataclass
class UploadsRepository:
    session: AsyncSession
    storage: StorageClient

    async def create_presigned_url(self, payload: upload_schema.PresignRequest) -> upload_schema.PresignResponse:
        max_bytes = settings.uploads_max_size_mb * 1024 * 1024
        if payload.size_bytes > max_bytes:
            raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="File too large")
        key = self._generate_key(payload.filename)
        presigned = await self.storage.presign_put_object(
            key=key,
            content_type=payload.content_type,
            size_bytes=payload.size_bytes,
        )
        return upload_schema.PresignResponse(
            url=presigned.url,
            key=presigned.key,
            headers=dict(presigned.headers),
            expires_in_sec=presigned.expires_in_sec,
        )

    async def start_multipart_upload(
        self, payload: upload_schema.MultipartStartRequest
    ) -> upload_schema.MultipartStartResponse:
        key = self._generate_key(payload.filename)
        key, upload_id = await self.storage.presign_multipart_start(
            key=key,
            content_type=payload.content_type,
        )
        return upload_schema.MultipartStartResponse(key=key, upload_id=upload_id)

    async def get_part_upload_url(
        self, key: str, upload_id: str, part_number: int
    ) -> upload_schema.MultipartPartUrlResponse:
        url = await self.storage.presign_multipart_part(
            key=key,
            upload_id=upload_id,
            part_number=part_number,
        )
        return upload_schema.MultipartPartUrlResponse(url=url)

    async def complete_multipart_upload(
        self, payload: upload_schema.MultipartCompleteRequest
    ) -> None:
        parts = [(part.part_number, part.etag) for part in payload.parts]
        if not parts:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No parts provided")
        await self.storage.complete_multipart_upload(
            key=payload.key,
            upload_id=payload.upload_id,
            parts=parts,
        )

    def _generate_key(self, filename: str) -> str:
        safe_name = Path(filename).name.replace(" ", "_")
        return f"media/{uuid4()}_{safe_name}"
