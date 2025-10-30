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


@router.post("/refresh", response_model=auth_schema.RefreshTokenResponse)
async def refresh_token(
    payload: auth_schema.RefreshTokenRequest,
    response: Response,
    auth_repository: AuthRepository = Depends(deps.get_auth_repository),
) -> auth_schema.RefreshTokenResponse:
    tokens = await auth_repository.refresh_tokens(payload.refresh_token)
    auth_repository.attach_tokens(response, tokens)
    return auth_schema.RefreshTokenResponse(
        access_token=tokens.access,
        refresh_token=tokens.refresh,
    )


@router.post("/logout")
async def logout(
    response: Response,
    auth_repository: AuthRepository = Depends(deps.get_auth_repository),
) -> dict[str, str]:
    auth_repository.clear_tokens(response)
    return {"message": "Successfully logged out"}


@router.get("/me", response_model=user_schema.User)
async def get_me(current_user: user_schema.User = Depends(deps.get_current_user_schema)) -> user_schema.User:
    return current_user
