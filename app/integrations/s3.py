from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import boto3
from botocore.config import Config

from app.core.config import settings
from app.integrations.storage import PresignedUrl, StorageClient


@dataclass
class S3StorageClient(StorageClient):
    _client: Any | None = field(default=None, init=False, repr=False)

    def _get_client(self) -> Any:
        if self._client is None:
            session = boto3.session.Session()
            params: dict[str, Any] = {
                "service_name": "s3",
                "region_name": settings.storage_region,
            }
            if settings.storage_endpoint_url:
                params["endpoint_url"] = str(settings.storage_endpoint_url)
            if settings.storage_access_key and settings.storage_secret_key:
                params["aws_access_key_id"] = settings.storage_access_key
                params["aws_secret_access_key"] = settings.storage_secret_key
            if settings.storage_use_path_style:
                params.setdefault("config", Config(s3={"addressing_style": "path"}))
            self._client = session.client(**params)
        return self._client

    async def presign_put_object(self, *, key: str, content_type: str, size_bytes: int) -> PresignedUrl:
        client = self._get_client()
        params = {
            "Bucket": settings.storage_bucket,
            "Key": key,
            "ContentType": content_type,
        }
        url = await asyncio.to_thread(
            client.generate_presigned_url,
            "put_object",
            Params=params,
            ExpiresIn=settings.presign_ttl_seconds,
        )
        headers = {"Content-Type": content_type}
        return PresignedUrl(url=url, key=key, headers=headers, expires_in_sec=settings.presign_ttl_seconds)

    async def presign_get_object(self, *, key: str) -> PresignedUrl:
        client = self._get_client()
        url = await asyncio.to_thread(
            client.generate_presigned_url,
            "get_object",
            Params={
                "Bucket": settings.storage_bucket,
                "Key": key,
            },
            ExpiresIn=settings.presign_ttl_seconds,
        )
        return PresignedUrl(url=url, key=key, headers={}, expires_in_sec=settings.presign_ttl_seconds)

    async def presign_multipart_start(self, *, key: str, content_type: str) -> tuple[str, str]:
        client = self._get_client()
        response = await asyncio.to_thread(
            client.create_multipart_upload,
            Bucket=settings.storage_bucket,
            Key=key,
            ContentType=content_type,
        )
        return response["Key"], response["UploadId"]

    async def presign_multipart_part(self, *, key: str, upload_id: str, part_number: int) -> str:
        client = self._get_client()
        url = await asyncio.to_thread(
            client.generate_presigned_url,
            "upload_part",
            Params={
                "Bucket": settings.storage_bucket,
                "Key": key,
                "UploadId": upload_id,
                "PartNumber": part_number,
            },
            ExpiresIn=settings.presign_ttl_seconds,
        )
        return url

    async def complete_multipart_upload(
        self,
        *,
        key: str,
        upload_id: str,
        parts: list[tuple[int, str]],
    ) -> None:
        client = self._get_client()
        await asyncio.to_thread(
            client.complete_multipart_upload,
            Bucket=settings.storage_bucket,
            Key=key,
            UploadId=upload_id,
            MultipartUpload={
                "Parts": [
                    {"ETag": etag, "PartNumber": part_number}
                    for part_number, etag in parts
                ]
            },
        )

    async def download_file(self, *, key: str, destination: Path) -> Path:
        client = self._get_client()
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            await asyncio.to_thread(
                client.download_file,
                Bucket=settings.storage_bucket,
                Key=key,
                Filename=str(destination),
            )
        except Exception:  # pragma: no cover - network fallback
            await asyncio.to_thread(self._download_via_stream, client, key, destination)
        return destination

    def _download_via_stream(self, client: Any, key: str, destination: Path) -> None:
        response = client.get_object(Bucket=settings.storage_bucket, Key=key)
        body = response["Body"]
        try:
            with destination.open("wb") as file_obj:
                for chunk in iter(lambda: body.read(1024 * 1024), b""):
                    if chunk:
                        file_obj.write(chunk)
        finally:
            body.close()
