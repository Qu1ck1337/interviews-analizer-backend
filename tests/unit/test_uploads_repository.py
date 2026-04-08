from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.core.config import settings
from app.integrations.storage import PresignedUrl
from app.repositories.uploads import UploadsRepository
from app.schemas.upload import MultipartCompleteRequest, MultipartPart, PresignRequest


class StorageStub:
    def __init__(self) -> None:
        self.last_put_payload: dict[str, object] | None = None
        self.completed_payload: dict[str, object] | None = None

    async def presign_put_object(self, *, key: str, content_type: str, size_bytes: int) -> PresignedUrl:
        self.last_put_payload = {
            "key": key,
            "content_type": content_type,
            "size_bytes": size_bytes,
        }
        return PresignedUrl(
            url=f"https://example.local/{key}",
            key=key,
            headers={"Content-Type": content_type},
            expires_in_sec=300,
        )

    async def presign_multipart_start(self, *, key: str, content_type: str) -> tuple[str, str]:
        return key, "upload-1"

    async def presign_multipart_part(self, *, key: str, upload_id: str, part_number: int) -> str:
        return f"https://example.local/{key}?part={part_number}&upload_id={upload_id}"

    async def complete_multipart_upload(self, *, key: str, upload_id: str, parts: list[tuple[int, str]]) -> None:
        self.completed_payload = {
            "key": key,
            "upload_id": upload_id,
            "parts": parts,
        }


@pytest.mark.unit
@pytest.mark.asyncio
async def test_create_presigned_url_rejects_large_file(monkeypatch: pytest.MonkeyPatch):
    storage = StorageStub()
    repository = UploadsRepository(session=SimpleNamespace(), storage=storage)
    monkeypatch.setattr(settings, "uploads_max_size_mb", 1)

    with pytest.raises(HTTPException) as error:
        await repository.create_presigned_url(
            PresignRequest(
                filename="audio.mp3",
                content_type="audio/mpeg",
                size_bytes=2 * 1024 * 1024,
            )
        )

    assert error.value.status_code == 413


@pytest.mark.unit
@pytest.mark.asyncio
async def test_create_presigned_url_success(monkeypatch: pytest.MonkeyPatch):
    storage = StorageStub()
    repository = UploadsRepository(session=SimpleNamespace(), storage=storage)
    monkeypatch.setattr(settings, "uploads_max_size_mb", 100)

    response = await repository.create_presigned_url(
        PresignRequest(
            filename="session video.mp4",
            content_type="video/mp4",
            size_bytes=1024,
        )
    )

    assert response.url.startswith("https://example.local/media/")
    assert response.key.startswith("media/")
    assert response.headers["Content-Type"] == "video/mp4"
    assert storage.last_put_payload is not None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_complete_multipart_requires_parts():
    storage = StorageStub()
    repository = UploadsRepository(session=SimpleNamespace(), storage=storage)

    with pytest.raises(HTTPException) as error:
        await repository.complete_multipart_upload(
            MultipartCompleteRequest(key="media/key", upload_id="u1", parts=[])
        )

    assert error.value.status_code == 400
    assert error.value.detail == "No parts provided"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_complete_multipart_success_sends_parts_to_storage():
    storage = StorageStub()
    repository = UploadsRepository(session=SimpleNamespace(), storage=storage)

    await repository.complete_multipart_upload(
        MultipartCompleteRequest(
            key="media/key",
            upload_id="u1",
            parts=[
                MultipartPart(part_number=1, etag="etag-1"),
                MultipartPart(part_number=2, etag="etag-2"),
            ],
        )
    )

    assert storage.completed_payload == {
        "key": "media/key",
        "upload_id": "u1",
        "parts": [(1, "etag-1"), (2, "etag-2")],
    }


@pytest.mark.unit
def test_generate_key_sanitizes_filename():
    repository = UploadsRepository(session=SimpleNamespace(), storage=StorageStub())

    key = repository._generate_key("../../some folder/interview recording.mp4")

    assert key.startswith("media/")
    assert " " not in key
    assert "interview_recording.mp4" in key
