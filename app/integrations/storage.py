from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


@dataclass
class PresignedUrl:
    url: str
    key: str
    headers: Mapping[str, str]
    expires_in_sec: int


class StorageClient:
    async def presign_put_object(self, *, key: str, content_type: str, size_bytes: int) -> PresignedUrl:
        raise NotImplementedError

    async def presign_get_object(self, *, key: str) -> PresignedUrl:
        raise NotImplementedError

    async def presign_multipart_start(self, *, key: str, content_type: str) -> tuple[str, str]:
        raise NotImplementedError

    async def presign_multipart_part(self, *, key: str, upload_id: str, part_number: int) -> str:
        raise NotImplementedError

    async def complete_multipart_upload(
        self,
        *,
        key: str,
        upload_id: str,
        parts: list[tuple[int, str]],
    ) -> None:
        raise NotImplementedError

    async def download_file(self, *, key: str, destination: Path) -> Path:
        raise NotImplementedError
