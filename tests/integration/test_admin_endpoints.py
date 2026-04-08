from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.api import deps


class AdminRepositoryStub:
    async def list_model_runs(self, *, interview_id, provider, model):
        return {
            "items": [
                {
                    "id": str(uuid4()),
                    "interview_id": str(interview_id or uuid4()),
                    "provider": provider or "google-genai",
                    "model": model or "gemini-1.5-pro",
                    "prompt_hash": "hash123",
                    "cost": 0.12,
                    "tokens_in": 120,
                    "tokens_out": 340,
                    "started_at": datetime.now(timezone.utc).isoformat(),
                }
            ]
        }


@pytest.fixture
def admin_repo():
    return AdminRepositoryStub()


@pytest.mark.integration
def test_admin_endpoint_forbidden_for_non_admin(client, app, admin_repo):
    async def _get_current_user():
        return SimpleNamespace(role="user")

    async def _get_admin_repository():
        return admin_repo

    app.dependency_overrides[deps.get_current_user] = _get_current_user
    app.dependency_overrides[deps.get_admin_repository] = _get_admin_repository

    response = client.get("/v1/admin/model_runs")

    assert response.status_code == 403
    assert response.json()["detail"] == "Forbidden"


@pytest.mark.integration
def test_admin_endpoint_returns_runs_for_admin(client, app, admin_repo):
    async def _get_current_user():
        return SimpleNamespace(role="admin")

    async def _get_admin_repository():
        return admin_repo

    app.dependency_overrides[deps.get_current_user] = _get_current_user
    app.dependency_overrides[deps.get_admin_repository] = _get_admin_repository

    interview_id = uuid4()
    response = client.get(
        f"/v1/admin/model_runs?interview_id={interview_id}&provider=openai&model=gpt-4o-mini"
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["provider"] == "openai"
    assert body["items"][0]["model"] == "gpt-4o-mini"
