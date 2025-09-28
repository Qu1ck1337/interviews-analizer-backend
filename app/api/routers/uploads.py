from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.api import deps
from app.schemas import upload as upload_schema
from app.repositories.uploads import UploadsRepository

router = APIRouter(prefix="/uploads")


@router.post("/presign", response_model=upload_schema.PresignResponse)
async def create_presigned_url(
    payload: upload_schema.PresignRequest,
    repository: UploadsRepository = Depends(deps.get_uploads_repository),
) -> upload_schema.PresignResponse:
    return await repository.create_presigned_url(payload)


@router.post("/multipart/start", response_model=upload_schema.MultipartStartResponse)
async def start_multipart_upload(
    payload: upload_schema.MultipartStartRequest,
    repository: UploadsRepository = Depends(deps.get_uploads_repository),
) -> upload_schema.MultipartStartResponse:
    return await repository.start_multipart_upload(payload)


@router.get("/multipart/part-url", response_model=upload_schema.MultipartPartUrlResponse)
async def get_multipart_part_url(
    key: str = Query(...),
    upload_id: str = Query(...),
    part_number: int = Query(..., ge=1),
    repository: UploadsRepository = Depends(deps.get_uploads_repository),
) -> upload_schema.MultipartPartUrlResponse:
    return await repository.get_part_upload_url(key=key, upload_id=upload_id, part_number=part_number)


@router.post("/multipart/complete")
async def complete_multipart(
    payload: upload_schema.MultipartCompleteRequest,
    repository: UploadsRepository = Depends(deps.get_uploads_repository),
) -> dict[str, bool]:
    await repository.complete_multipart_upload(payload)
    return {"ok": True}
