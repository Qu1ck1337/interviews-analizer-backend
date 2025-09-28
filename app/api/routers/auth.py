from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status

from app.api import deps
from app.schemas import auth as auth_schema
from app.schemas import user as user_schema
from app.repositories.auth import AuthRepository

router = APIRouter(prefix="/auth")


@router.post("/register", response_model=auth_schema.AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: auth_schema.AuthRegisterRequest,
    response: Response,
    auth_repository: AuthRepository = Depends(deps.get_auth_repository),
) -> auth_schema.AuthResponse:
    user = await auth_repository.register(payload)
    tokens = auth_repository.create_tokens(str(user.id))
    auth_repository.attach_tokens(response, tokens)
    return auth_repository.build_auth_response(user, tokens)


@router.post("/login", response_model=auth_schema.AuthResponse)
async def login(
    payload: auth_schema.AuthLoginRequest,
    response: Response,
    auth_repository: AuthRepository = Depends(deps.get_auth_repository),
) -> auth_schema.AuthResponse:
    user = await auth_repository.authenticate(payload)
    tokens = auth_repository.create_tokens(str(user.id))
    auth_repository.attach_tokens(response, tokens)
    return auth_repository.build_auth_response(user, tokens)


@router.get("/me", response_model=user_schema.User)
async def get_me(current_user: user_schema.User = Depends(deps.get_current_user_schema)) -> user_schema.User:
    return current_user
