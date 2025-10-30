from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

from fastapi import HTTPException, Response, status
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import EmailStr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db import models
from app.schemas import auth as auth_schema
from app.schemas import user as user_schema

pwd_context = CryptContext(
    schemes=["pbkdf2_sha256"], deprecated="auto", pbkdf2_sha256__default_rounds=310000
)


@dataclass
class AuthTokens:
    access: str
    refresh: str


class AuthRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def register(self, payload: auth_schema.AuthRegisterRequest) -> models.User:
        existing = await self.get_user_by_email(payload.email)
        if existing:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
        user = models.User(email=payload.email, password_hash=self.get_password_hash(payload.password))
        self.session.add(user)
        try:
            await self.session.commit()
        except IntegrityError as exc:  # pragma: no cover - double unique enforcement
            await self.session.rollback()
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered") from exc
        await self.session.refresh(user)
        return user

    async def authenticate(self, payload: auth_schema.AuthLoginRequest) -> models.User:
        user = await self.get_user_by_email(payload.email)
        if not user or not self.verify_password(payload.password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User inactive")
        return user

    async def get_user_from_token(self, token: str) -> models.User:
        return await self.decode_token(token)

    async def get_user_by_email(self, email: EmailStr) -> Optional[models.User]:
        stmt = select(models.User).where(models.User.email == email)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    def create_tokens(self, subject: str) -> AuthTokens:
        access = self._create_access_token(subject)
        refresh = self._create_refresh_token(subject)
        return AuthTokens(access=access, refresh=refresh)

    def attach_tokens(self, response: Response, tokens: AuthTokens) -> None:
        if not settings.use_cookie_auth:
            return
        response.set_cookie(
            key="access_token",
            value=tokens.access,
            httponly=True,
            secure=settings.cookie_secure,
            samesite=settings.cookie_samesite,
            domain=settings.cookie_domain,
            max_age=settings.jwt_access_token_expire_minutes * 60,
        )
        response.set_cookie(
            key="refresh_token",
            value=tokens.refresh,
            httponly=True,
            secure=settings.cookie_secure,
            samesite=settings.cookie_samesite,
            domain=settings.cookie_domain,
            max_age=settings.jwt_refresh_token_expire_days * 24 * 60 * 60,
        )

    def clear_tokens(self, response: Response) -> None:
        response.delete_cookie("access_token")
        response.delete_cookie("refresh_token")

    def build_auth_response(self, user: models.User, tokens: AuthTokens | None) -> auth_schema.AuthResponse:
        bearer_token = tokens.access if tokens else None
        refresh_token = tokens.refresh if tokens else None
        return auth_schema.AuthResponse(
            user=user_schema.User.model_validate(user, from_attributes=True),
            token=bearer_token,
            refresh_token=refresh_token,
        )

    def _create_access_token(self, subject: str, expires_delta: timedelta | None = None) -> str:
        expire = datetime.utcnow() + (expires_delta or timedelta(minutes=settings.jwt_access_token_expire_minutes))
        to_encode = {"sub": subject, "exp": expire}
        return jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)

    def _create_refresh_token(self, subject: str) -> str:
        expire = datetime.utcnow() + timedelta(days=settings.jwt_refresh_token_expire_days)
        to_encode = {"sub": subject, "exp": expire, "type": "refresh"}
        return jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        return pwd_context.verify(plain_password, hashed_password)

    def get_password_hash(self, password: str) -> str:
        return pwd_context.hash(password)

    async def refresh_tokens(self, refresh_token: str) -> AuthTokens:
        """Обновляет access и refresh токены используя валидный refresh токен"""
        user = await self.decode_token(refresh_token, token_type="refresh")
        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User inactive")
        return self.create_tokens(str(user.id))

    async def decode_token(self, token: str, token_type: str = "access") -> models.User:
        try:
            payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        except JWTError as exc:  # pragma: no cover - re-raised with HTTP semantics
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc
        if payload.get("type") == "refresh" and token_type != "refresh":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")
        if payload.get("type") != "refresh" and token_type == "refresh":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")
        subject = payload.get("sub")
        if subject is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject")
        user = await self.session.get(models.User, subject)
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
        return user


__all__ = ["AuthRepository", "AuthTokens"]
