from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from app.api import deps


def _segment(interview_id: UUID, *, text: str, speaker: str = "Candidate") -> dict[str, object]:
    return {
        "id": str(uuid4()),
        "interview_id": str(interview_id),
        "t_start": 1.0,
        "t_end": 2.0,
        "speaker": speaker,
        "text": text,
        "confidence": 0.9,
    }


class AuthRepositoryStub:
    def __init__(self, user):
        self.user = user

    async def decode_token(self, _token: str):
        return self.user


class TranscriptRepositoryStub:
    def __init__(self, interview_id: UUID):
        self.interview_id = interview_id

    async def list_segments(self, **_kwargs):
        return {
            "items": [
                _segment(self.interview_id, text="hello from transcript"),
            ],
            "count": 1,
            "page": 1,
            "page_size": 50,
        }

    async def export(self, *, format: str, **_kwargs):
        if format == "txt":
            return "text/plain", "[Candidate] hello from transcript"
        return "application/json", "{}"


@pytest.fixture
def transcript_state(sample_user):
    interview_id = uuid4()
    return {
        "auth": AuthRepositoryStub(sample_user),
        "repo": TranscriptRepositoryStub(interview_id),
        "interview_id": interview_id,
    }


@pytest.fixture
def override_transcript_dependencies(app, transcript_state):
    async def _get_auth_repo():
        return transcript_state["auth"]

    async def _get_transcript_repo():
        return transcript_state["repo"]

    app.dependency_overrides[deps.get_auth_repository] = _get_auth_repo
    app.dependency_overrides[deps.get_transcript_repository] = _get_transcript_repo


@pytest.mark.integration
def test_list_transcript_segments_success(client, override_transcript_dependencies, auth_headers, transcript_state):
    response = client.get(
        f"/v1/interviews/{transcript_state['interview_id']}/transcript?q=hello",
        headers=auth_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 1
    assert body["items"][0]["text"] == "hello from transcript"


@pytest.mark.integration
def test_export_transcript_txt_success(client, override_transcript_dependencies, auth_headers, transcript_state):
    response = client.get(
        f"/v1/interviews/{transcript_state['interview_id']}/transcript/export?format=txt",
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert "hello from transcript" in response.text


@pytest.mark.integration
def test_export_transcript_invalid_format_validation(client, override_transcript_dependencies, auth_headers, transcript_state):
    response = client.get(
        f"/v1/interviews/{transcript_state['interview_id']}/transcript/export?format=xml",
        headers=auth_headers,
    )

    assert response.status_code == 422
