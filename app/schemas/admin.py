from __future__ import annotations

from datetime import datetime
from typing import List
from uuid import UUID

from app.core.rbac import Role
from app.schemas.base import APIModel
from app.schemas.user import User


class ModelRun(APIModel):
    id: UUID
    interview_id: UUID
    provider: str
    model: str
    prompt_hash: str
    cost: float
    tokens_in: int
    tokens_out: int
    started_at: datetime


class ModelRunList(APIModel):
    items: List[ModelRun]


class UpdateUserRoleRequest(APIModel):
    role: Role


class UpdateUserRoleResponse(APIModel):
    user: User
