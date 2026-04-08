from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException

from app.api import deps


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class AuthRepositoryStub:
    def __init__(self, user: SimpleNamespace) -> None:
        self.user = user

    async def decode_token(self, _token: str):
        return self.user


class InterviewsRepositoryStub:
    def __init__(self, user_id: UUID) -> None:
        self.user_id = user_id
        self.last_idempotency_key: str | None = None
        self.interview_id = uuid4()
        self.job_id = uuid4()

    async def list_interviews(self, *, user_id: UUID, page: int, page_size: int, status=None):
        assert user_id == self.user_id
        item = {
            "id": str(self.interview_id),
            "user_id": str(self.user_id),
            "title": "Mock Interview",
            "media_uri": "s3://interviews/mock.mp4",
            "duration_sec": 900,
            "lang": "en",
            "status": status or "processing",
            "created_at": _now_iso(),
        }
        return {
            "items": [item],
            "total": 1,
            "page": page,
            "page_size": page_size,
        }

    async def create_interview(self, *, user_id: UUID, payload, idempotency_key: str | None):
        assert user_id == self.user_id
        self.last_idempotency_key = idempotency_key
        return {
            "interview": {
                "id": str(self.interview_id),
                "user_id": str(self.user_id),
                "title": payload.title,
                "media_uri": f"s3://interviews/{payload.media_key}",
                "duration_sec": None,
                "lang": payload.lang,
                "status": "processing",
                "created_at": _now_iso(),
            },
            "job": {
                "id": str(self.job_id),
                "interview_id": str(self.interview_id),
                "state": "PENDING",
                "current_step": "probe_media",
                "progress": 0,
                "started_at": None,
                "finished_at": None,
                "error": None,
            },
        }

    async def get_interview(self, *, interview_id: UUID, user_id: UUID):
        if interview_id != self.interview_id:
            raise HTTPException(status_code=404, detail="Interview not found")
        assert user_id == self.user_id
        return {
            "interview": {
                "id": str(self.interview_id),
                "user_id": str(self.user_id),
                "title": "Mock Interview",
                "media_uri": "s3://interviews/mock.mp4",
                "duration_sec": 900,
                "lang": "en",
                "status": "processing",
                "created_at": _now_iso(),
            },
            "last_job": {
                "id": str(self.job_id),
                "interview_id": str(self.interview_id),
                "state": "RUNNING",
                "current_step": "analysis",
                "progress": 42,
                "started_at": _now_iso(),
                "finished_at": None,
                "error": None,
            },
        }

    async def update_interview(self, *, interview_id: UUID, user_id: UUID, payload):
        if interview_id != self.interview_id:
            raise HTTPException(status_code=404, detail="Interview not found")
        assert user_id == self.user_id
        return {
            "id": str(self.interview_id),
            "user_id": str(self.user_id),
            "title": payload.title,
            "media_uri": "s3://interviews/mock.mp4",
            "duration_sec": 900,
            "lang": "en",
            "status": "processing",
            "created_at": _now_iso(),
        }

    async def delete_interview(self, *, interview_id: UUID, user_id: UUID):
        if interview_id != self.interview_id:
            raise HTTPException(status_code=404, detail="Interview not found")
        assert user_id == self.user_id

    async def rebuild_interview(self, *, interview_id: UUID, user_id: UUID, payload):
        if interview_id != self.interview_id:
            raise HTTPException(status_code=404, detail="Interview not found")
        assert user_id == self.user_id
        return {
            "id": str(uuid4()),
            "interview_id": str(self.interview_id),
            "state": "PENDING",
            "current_step": "probe_media",
            "progress": 0,
            "started_at": None,
            "finished_at": None,
            "error": None,
        }


@pytest.fixture
def interview_repositories(sample_user):
    return {
        "auth": AuthRepositoryStub(sample_user),
        "interviews": InterviewsRepositoryStub(sample_user.id),
    }


@pytest.fixture
def override_interview_dependencies(app, interview_repositories):
    async def _get_auth_repo():
        return interview_repositories["auth"]

    async def _get_interviews_repo():
        return interview_repositories["interviews"]

    app.dependency_overrides[deps.get_auth_repository] = _get_auth_repo
    app.dependency_overrides[deps.get_interviews_repository] = _get_interviews_repo


@pytest.mark.integration
def test_protected_interviews_require_authentication(client, override_interview_dependencies):
    response = client.get("/v1/interviews")

    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"


@pytest.mark.integration
def test_list_interviews_success(client, override_interview_dependencies, auth_headers):
    response = client.get("/v1/interviews?page=1&page_size=20", headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["title"] == "Mock Interview"


@pytest.mark.integration
def test_list_interviews_validation_error_for_page_zero(client, override_interview_dependencies, auth_headers):
    response = client.get("/v1/interviews?page=0", headers=auth_headers)

    assert response.status_code == 422


@pytest.mark.integration
def test_create_interview_passes_idempotency_key(client, override_interview_dependencies, auth_headers, interview_repositories):
    headers = {**auth_headers, "Idempotency-Key": "idem-123"}
    response = client.post(
        "/v1/interviews",
        headers=headers,
        json={
            "media_key": "uploads/meeting.mp4",
            "title": "Interview #1",
            "lang": "ru",
        },
    )

    assert response.status_code == 201
    assert response.json()["interview"]["title"] == "Interview #1"
    assert interview_repositories["interviews"].last_idempotency_key == "idem-123"


@pytest.mark.integration
def test_get_interview_not_found(client, override_interview_dependencies, auth_headers):
    response = client.get(f"/v1/interviews/{uuid4()}", headers=auth_headers)

    assert response.status_code == 404


@pytest.mark.integration
def test_update_interview_success(client, override_interview_dependencies, auth_headers, interview_repositories):
    interview_id = interview_repositories["interviews"].interview_id
    response = client.patch(
        f"/v1/interviews/{interview_id}",
        headers=auth_headers,
        json={"title": "Updated title"},
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Updated title"


@pytest.mark.integration
def test_delete_interview_returns_204(client, override_interview_dependencies, auth_headers, interview_repositories):
    interview_id = interview_repositories["interviews"].interview_id
    response = client.delete(f"/v1/interviews/{interview_id}", headers=auth_headers)

    assert response.status_code == 204


@pytest.mark.integration
def test_rebuild_interview_returns_202(client, override_interview_dependencies, auth_headers, interview_repositories):
    interview_id = interview_repositories["interviews"].interview_id
    response = client.post(
        f"/v1/interviews/{interview_id}/rebuild",
        headers=auth_headers,
        json={"lang": "en", "flags": {"rerun_qa": True}},
    )

    assert response.status_code == 202
    assert response.json()["state"] == "PENDING"
