from __future__ import annotations

from pydantic import EmailStr, Field

from app.schemas.base import APIModel
from app.schemas.user import User


class AuthRegisterRequest(APIModel):
    email: EmailStr
    password: str = Field(min_length=8)


class AuthLoginRequest(APIModel):
    email: EmailStr
    password: str


class AuthResponse(APIModel):
    user: User
    token: str | None = Field(default=None, description="Bearer JWT (если используется bearerAuth)")
    refresh_token: str | None = Field(default=None, description="Refresh JWT для обновления access токена")


class RefreshTokenRequest(APIModel):
    refresh_token: str


class RefreshTokenResponse(APIModel):
    access_token: str
    refresh_token: str
