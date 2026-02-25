from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import EmailStr, Field

from app.core.rbac import Role, normalize_role, permission_values
from app.schemas.base import APIModel


class User(APIModel):
    id: UUID
    email: EmailStr
    plan: Optional[str] = None
    created_at: datetime
    role: Role = Role.user
    permissions: list[str] = Field(default_factory=list)

    @classmethod
    def from_db(cls, user: Any) -> "User":
        role = normalize_role(getattr(user, "role", None))
        return cls(
            id=user.id,
            email=user.email,
            plan=user.plan,
            created_at=user.created_at,
            role=role,
            permissions=permission_values(role),
        )
