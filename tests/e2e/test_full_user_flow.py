from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException

from app.api import deps
from app.repositories.auth import AuthTokens
from app.schemas import auth as auth_schema
from app.schemas import interview as interview_schema
from app.schemas import user as user_schema


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class ScenarioState:
    def __init__(self) -> None:
        self.user = SimpleNamespace(
            id=uuid4(),
            email="e2e@example.com",
            plan="pro",
            role="user",
            is_active=True,
            created_at=datetime.now(timezone.utc),
        )
        self.access_token = "e2e-access-token"
        self.refresh_token = "e2e-refresh-token"
        self.interviews: dict[UUID, dict[str, object]] = {}
        self.latest_job_by_interview: dict[UUID, dict[str, object]] = {}


class AuthRepositoryScenario:
    def __init__(self, state: ScenarioState) -> None:
        self.state = state

    async def authenticate(self, payload: auth_schema.AuthLoginRequest):
        if payload.email != self.state.user.email or payload.password != "StrongPass123":
            raise HTTPException(status_code=401, detail="Invalid credentials")
        return self.state.user

    async def register(self, payload: auth_schema.AuthRegisterRequest):
        user = SimpleNamespace(
            id=uuid4(),
            email=payload.email,
            plan="free",
            role="user",
            is_active=True,
            created_at=datetime.now(timezone.utc),
        )
        self.state.user = user
        return user

    async def refresh_tokens(self, refresh_token: str):
        if refresh_token != self.state.refresh_token:
            raise HTTPException(status_code=401, detail="Invalid token")
        return AuthTokens(access=self.state.access_token, refresh=self.state.refresh_token)

    async def decode_token(self, token: str):
        if token != self.state.access_token:
            raise HTTPException(status_code=401, detail="Invalid token")
        return self.state.user

    def create_tokens(self, _subject: str):
        return AuthTokens(access=self.state.access_token, refresh=self.state.refresh_token)

    def attach_tokens(self, response, tokens: AuthTokens):
        response.set_cookie("access_token", tokens.access, httponly=True)
        response.set_cookie("refresh_token", tokens.refresh, httponly=True)

    def clear_tokens(self, response):
        response.delete_cookie("access_token")
        response.delete_cookie("refresh_token")

    def build_auth_response(self, user, tokens: AuthTokens | None):
        return auth_schema.AuthResponse(
            user=user_schema.User.model_validate(user, from_attributes=True),
            token=tokens.access if tokens else None,
            refresh_token=tokens.refresh if tokens else None,
        )


class InterviewsRepositoryScenario:
    def __init__(self, state: ScenarioState) -> None:
        self.state = state

    async def create_interview(self, *, user_id: UUID, payload, idempotency_key: str | None):
        interview_id = uuid4()
        job_id = uuid4()
        interview = {
            "id": str(interview_id),
            "user_id": str(user_id),
            "title": payload.title,
            "media_uri": f"s3://interviews/{payload.media_key}",
            "duration_sec": None,
            "lang": payload.lang,
            "status": "processing",
            "created_at": _now_iso(),
        }
        job = {
            "id": str(job_id),
            "interview_id": str(interview_id),
            "state": "PENDING",
            "current_step": "probe_media",
            "progress": 0,
            "started_at": None,
            "finished_at": None,
            "error": None,
        }
        self.state.interviews[interview_id] = interview
        self.state.latest_job_by_interview[interview_id] = job
        return {"interview": interview, "job": job}

    async def list_interviews(self, *, user_id: UUID, page: int, page_size: int, status=None):
        items = [item for item in self.state.interviews.values() if item["user_id"] == str(user_id)]
        if status:
            items = [item for item in items if item["status"] == status]
        return {
            "items": items,
            "total": len(items),
            "page": page,
            "page_size": page_size,
        }

    async def get_interview(self, *, interview_id: UUID, user_id: UUID):
        interview = self.state.interviews.get(interview_id)
        if not interview or interview["user_id"] != str(user_id):
            raise HTTPException(status_code=404, detail="Interview not found")
        return {
            "interview": interview,
            "last_job": self.state.latest_job_by_interview.get(interview_id),
        }

    async def update_interview(self, *, interview_id: UUID, user_id: UUID, payload):
        interview = self.state.interviews.get(interview_id)
        if not interview or interview["user_id"] != str(user_id):
            raise HTTPException(status_code=404, detail="Interview not found")
        interview["title"] = payload.title
        return interview

    async def delete_interview(self, *, interview_id: UUID, user_id: UUID):
        interview = self.state.interviews.get(interview_id)
        if not interview or interview["user_id"] != str(user_id):
            raise HTTPException(status_code=404, detail="Interview not found")
        self.state.interviews.pop(interview_id, None)
        self.state.latest_job_by_interview.pop(interview_id, None)

    async def rebuild_interview(self, *, interview_id: UUID, user_id: UUID, payload):
        interview = self.state.interviews.get(interview_id)
        if not interview or interview["user_id"] != str(user_id):
            raise HTTPException(status_code=404, detail="Interview not found")
        rebuild_job = {
            "id": str(uuid4()),
            "interview_id": str(interview_id),
            "state": "RUNNING",
            "current_step": "analysis",
            "progress": 10,
            "started_at": _now_iso(),
            "finished_at": None,
            "error": None,
        }
        self.state.latest_job_by_interview[interview_id] = rebuild_job
        return rebuild_job


class JobsRepositoryScenario:
    def __init__(self, state: ScenarioState) -> None:
        self.state = state

    async def latest_job(self, *, interview_id: UUID, user_id: UUID):
        interview = self.state.interviews.get(interview_id)
        if not interview or interview["user_id"] != str(user_id):
            raise HTTPException(status_code=404, detail="Interview not found")
        job = self.state.latest_job_by_interview.get(interview_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        return job


@pytest.fixture
def scenario():
    state = ScenarioState()
    return {
        "state": state,
        "auth_repo": AuthRepositoryScenario(state),
        "interviews_repo": InterviewsRepositoryScenario(state),
        "jobs_repo": JobsRepositoryScenario(state),
    }


@pytest.fixture
def override_scenario_dependencies(app, scenario):
    async def _get_auth_repository():
        return scenario["auth_repo"]

    async def _get_interviews_repository():
        return scenario["interviews_repo"]

    async def _get_jobs_repository():
        return scenario["jobs_repo"]

    app.dependency_overrides[deps.get_auth_repository] = _get_auth_repository
    app.dependency_overrides[deps.get_interviews_repository] = _get_interviews_repository
    app.dependency_overrides[deps.get_jobs_repository] = _get_jobs_repository


@pytest.mark.e2e
def test_user_session_and_crud_flow(client, override_scenario_dependencies):
    login_response = client.post(
        "/v1/auth/login",
        json={"email": "e2e@example.com", "password": "StrongPass123"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["token"]
    assert token == "e2e-access-token"

    headers = {"Authorization": f"Bearer {token}", "Idempotency-Key": "e2e-create-1"}

    create_response = client.post(
        "/v1/interviews",
        headers=headers,
        json={"media_key": "uploads/session.mp4", "title": "Senior Backend"},
    )
    assert create_response.status_code == 201
    created_interview_id = create_response.json()["interview"]["id"]

    list_response = client.get("/v1/interviews?page=1&page_size=10", headers=headers)
    assert list_response.status_code == 200
    assert list_response.json()["total"] == 1

    detail_response = client.get(f"/v1/interviews/{created_interview_id}", headers=headers)
    assert detail_response.status_code == 200
    assert detail_response.json()["interview"]["title"] == "Senior Backend"

    latest_job_response = client.get(
        f"/v1/interviews/{created_interview_id}/jobs/latest",
        headers=headers,
    )
    assert latest_job_response.status_code == 200
    assert latest_job_response.json()["state"] == "PENDING"

    rebuild_response = client.post(
        f"/v1/interviews/{created_interview_id}/rebuild",
        headers=headers,
        json={"flags": {"rerun_summary": True}},
    )
    assert rebuild_response.status_code == 202
    assert rebuild_response.json()["state"] == "RUNNING"

    logout_response = client.post("/v1/auth/logout")
    assert logout_response.status_code == 200
    assert logout_response.json()["message"] == "Successfully logged out"
