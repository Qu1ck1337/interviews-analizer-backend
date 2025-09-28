from __future__ import annotations

from datetime import datetime
from typing import Generic, Iterable, Optional, Sequence, TypeVar

from pydantic import BaseModel, ConfigDict, Field

ModelT = TypeVar("ModelT")


class APIModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class Paginated(APIModel, Generic[ModelT]):
    items: Sequence[ModelT]
    total: int
    page: int = Field(ge=1, default=1)
    page_size: int = Field(ge=1, le=200, default=50)


class Timestamped(APIModel):
    created_at: datetime
    updated_at: Optional[datetime] = None
