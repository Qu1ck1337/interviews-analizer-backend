from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.api import deps
from app.core.rbac import Permission
from app.schemas import admin as admin_schema
from app.repositories.admin import AdminRepository

router = APIRouter(prefix="/admin")


@router.get("/model_runs", response_model=admin_schema.ModelRunList)
async def list_model_runs(
    interview_id: Optional[UUID] = Query(None),
    provider: Optional[str] = Query(None),
    model: Optional[str] = Query(None),
    _current_user=Depends(deps.require_permissions(Permission.admin_model_runs_read)),
    repository: AdminRepository = Depends(deps.get_admin_repository),
) -> admin_schema.ModelRunList:
    return await repository.list_model_runs(
        interview_id=interview_id,
        provider=provider,
        model=model,
    )


@router.patch("/users/{user_id}/role", response_model=admin_schema.UpdateUserRoleResponse)
async def update_user_role(
    user_id: UUID,
    payload: admin_schema.UpdateUserRoleRequest,
    _current_user=Depends(deps.require_permissions(Permission.admin_users_role_update)),
    repository: AdminRepository = Depends(deps.get_admin_repository),
) -> admin_schema.UpdateUserRoleResponse:
    user = await repository.update_user_role(user_id=user_id, role=payload.role)
    return admin_schema.UpdateUserRoleResponse(user=user)
