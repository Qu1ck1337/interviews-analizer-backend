from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.api import deps
from app.repositories.auth import AuthTokens
from app.schemas import auth as auth_schema
from app.schemas import user as user_schema


class AuthRepositoryStub:
    def __init__(self, user: SimpleNamespace) -> None:
        self.user = user

    async def register(self, payload: auth_schema.AuthRegisterRequest):
        return SimpleNamespace(
            id=uuid4(),
            email=payload.email,
            plan="free",
            role="user",
            is_active=True,
            created_at=datetime.now(timezone.utc),
        )

    async def authenticate(self, _payload: auth_schema.AuthLoginRequest):
        return self.user

    async def refresh_tokens(self, _refresh_token: str):
        return AuthTokens(access="new-access-token", refresh="new-refresh-token")

    async def decode_token(self, _token: str):
        return self.user

    def create_tokens(self, _subject: str):
        return AuthTokens(access="access-token", refresh="refresh-token")

    def attach_tokens(self, response, _tokens: AuthTokens):
        response.set_cookie("access_token", "access-token", httponly=True)

    def clear_tokens(self, response):
        response.delete_cookie("access_token")

    def build_auth_response(self, user, tokens: AuthTokens | None):
        return auth_schema.AuthResponse(
            user=user_schema.User.model_validate(user, from_attributes=True),
            token=tokens.access if tokens else None,
            refresh_token=tokens.refresh if tokens else None,
        )


@pytest.fixture
def auth_repo(sample_user):
    return AuthRepositoryStub(sample_user)


@pytest.fixture
def override_auth_dependencies(app, auth_repo, sample_user):
    async def _get_auth_repo():
        return auth_repo

    async def _get_current_user_schema():
        return user_schema.User.model_validate(sample_user, from_attributes=True)

    app.dependency_overrides[deps.get_auth_repository] = _get_auth_repo
    app.dependency_overrides[deps.get_current_user_schema] = _get_current_user_schema


@pytest.mark.integration
def test_register_success(client, override_auth_dependencies):
    response = client.post(
        "/v1/auth/register",
        json={"email": "new-user@example.com", "password": "StrongPass123"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["user"]["email"] == "new-user@example.com"
    assert body["token"] == "access-token"
    assert body["refresh_token"] == "refresh-token"


@pytest.mark.integration
def test_register_password_validation_error(client, override_auth_dependencies):
    response = client.post(
        "/v1/auth/register",
        json={"email": "new-user@example.com", "password": "123"},
    )

    assert response.status_code == 422


@pytest.mark.integration
def test_login_success(client, override_auth_dependencies, sample_user):
    response = client.post(
        "/v1/auth/login",
        json={"email": sample_user.email, "password": "StrongPass123"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["user"]["email"] == sample_user.email
    assert body["token"] == "access-token"


@pytest.mark.integration
def test_refresh_token_success(client, override_auth_dependencies):
    response = client.post(
        "/v1/auth/refresh",
        json={"refresh_token": "refresh-token"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "access_token": "new-access-token",
        "refresh_token": "new-refresh-token",
    }


@pytest.mark.integration
def test_me_returns_current_user_schema(client, override_auth_dependencies, sample_user):
    response = client.get("/v1/auth/me")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(sample_user.id)
    assert body["email"] == sample_user.email


@pytest.mark.integration
def test_logout_clears_session(client, override_auth_dependencies):
    response = client.post("/v1/auth/logout")

    assert response.status_code == 200
    assert response.json()["message"] == "Successfully logged out"
