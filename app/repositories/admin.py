from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import Role, normalize_role
from app.db import models
from app.schemas import admin as admin_schema
from app.schemas import user as user_schema


@dataclass
class AdminRepository:
    session: AsyncSession

    async def list_model_runs(
        self,
        *,
        interview_id: Optional[UUID],
        provider: Optional[str],
        model: Optional[str],
    ) -> admin_schema.ModelRunList:
        stmt = select(models.ModelRun)
        if interview_id:
            stmt = stmt.where(models.ModelRun.interview_id == interview_id)
        if provider:
            stmt = stmt.where(models.ModelRun.provider == provider)
        if model:
            stmt = stmt.where(models.ModelRun.model == model)
        stmt = stmt.order_by(models.ModelRun.started_at.desc())
        result = await self.session.execute(stmt)
        runs = [admin_schema.ModelRun.model_validate(run, from_attributes=True) for run in result.scalars().all()]
        return admin_schema.ModelRunList(items=runs)

    async def update_user_role(self, *, user_id: UUID, role: Role) -> user_schema.User:
        user = await self.session.get(models.User, user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        user.role = normalize_role(role).value
        await self.session.commit()
        await self.session.refresh(user)
        return user_schema.User.from_db(user)
