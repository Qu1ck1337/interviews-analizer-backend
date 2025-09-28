from __future__ import annotations

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api import deps
from app.schemas import admin as admin_schema
from app.repositories.admin import AdminRepository

router = APIRouter(prefix="/admin")


@router.get("/model_runs", response_model=admin_schema.ModelRunList)
async def list_model_runs(
    interview_id: Optional[UUID] = Query(None),
    provider: Optional[str] = Query(None),
    model: Optional[str] = Query(None),
    current_user=Depends(deps.get_current_user),
    repository: AdminRepository = Depends(deps.get_admin_repository),
) -> admin_schema.ModelRunList:
    if getattr(current_user, "role", "user") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
    return await repository.list_model_runs(
        interview_id=interview_id,
        provider=provider,
        model=model,
    )
