from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import EmailStr

from app.schemas.base import APIModel


class User(APIModel):
    id: UUID
    email: EmailStr
    plan: Optional[str] = None
    created_at: datetime
