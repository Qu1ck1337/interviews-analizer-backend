from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException, Response

from app.core.config import settings
from app.repositories.auth import AuthRepository


class SessionStub:
    def __init__(self, user: SimpleNamespace | None) -> None:
        self.user = user

    async def get(self, _model, subject):
        if self.user and str(self.user.id) == str(subject):
            return self.user
        return None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_decode_access_token_success():
    user = SimpleNamespace(
        id=uuid4(),
        email="user@example.com",
        password_hash="hash",
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )
    repository = AuthRepository(session=SessionStub(user))

    tokens = repository.create_tokens(str(user.id))
    decoded_user = await repository.decode_token(tokens.access)

    assert decoded_user.id == user.id


@pytest.mark.unit
@pytest.mark.asyncio
async def test_decode_refresh_token_as_access_rejected():
    user = SimpleNamespace(
        id=uuid4(),
        email="user@example.com",
        password_hash="hash",
        is_active=True,
        created_at=datetime.now(timezone.utc),
    )
    repository = AuthRepository(session=SessionStub(user))

    tokens = repository.create_tokens(str(user.id))
    with pytest.raises(HTTPException) as error:
        await repository.decode_token(tokens.refresh)

    assert error.value.status_code == 401
    assert error.value.detail == "Invalid token type"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_refresh_tokens_inactive_user_forbidden():
    user = SimpleNamespace(
        id=uuid4(),
        email="user@example.com",
        password_hash="hash",
        is_active=False,
        created_at=datetime.now(timezone.utc),
    )
    repository = AuthRepository(session=SessionStub(user))

    refresh_token = repository.create_tokens(str(user.id)).refresh
    with pytest.raises(HTTPException) as error:
        await repository.refresh_tokens(refresh_token)

    assert error.value.status_code == 403
    assert error.value.detail == "User inactive"


@pytest.mark.unit
def test_attach_tokens_sets_http_only_cookies(monkeypatch: pytest.MonkeyPatch):
    repository = AuthRepository(session=SessionStub(None))
    response = Response()

    monkeypatch.setattr(settings, "use_cookie_auth", True)
    tokens = repository.create_tokens(str(uuid4()))
    repository.attach_tokens(response, tokens)

    set_cookie_headers = [
        value.decode("utf-8") for key, value in response.raw_headers if key.lower() == b"set-cookie"
    ]

    assert any("access_token=" in cookie for cookie in set_cookie_headers)
    assert any("refresh_token=" in cookie for cookie in set_cookie_headers)


@pytest.mark.unit
def test_attach_tokens_no_cookies_when_cookie_auth_disabled(monkeypatch: pytest.MonkeyPatch):
    repository = AuthRepository(session=SessionStub(None))
    response = Response()

    monkeypatch.setattr(settings, "use_cookie_auth", False)
    tokens = repository.create_tokens(str(uuid4()))
    repository.attach_tokens(response, tokens)

    set_cookie_headers = [
        value.decode("utf-8") for key, value in response.raw_headers if key.lower() == b"set-cookie"
    ]
    assert set_cookie_headers == []
