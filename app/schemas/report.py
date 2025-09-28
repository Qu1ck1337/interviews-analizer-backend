from __future__ import annotations

from typing import Any, Dict

from pydantic import RootModel

from app.schemas.base import APIModel


class ReportLink(APIModel):
    uri: str


class ReportJson(RootModel[Dict[str, Any]]):
    pass
