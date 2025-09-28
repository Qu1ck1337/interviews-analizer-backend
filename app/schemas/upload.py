from __future__ import annotations

from typing import Dict, List

from pydantic import Field

from app.schemas.base import APIModel


class PresignRequest(APIModel):
    filename: str
    content_type: str
    size_bytes: int


class PresignResponse(APIModel):
    url: str
    key: str
    headers: Dict[str, str] = Field(default_factory=dict)
    expires_in_sec: int


class MultipartStartRequest(APIModel):
    filename: str
    content_type: str


class MultipartStartResponse(APIModel):
    key: str
    upload_id: str


class MultipartPartUrlResponse(APIModel):
    url: str


class MultipartPart(APIModel):
    part_number: int
    etag: str


class MultipartCompleteRequest(APIModel):
    key: str
    upload_id: str
    parts: List[MultipartPart]
