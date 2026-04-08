from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.db.models import Interview, Transcript
from app.repositories.transcript import TranscriptRepository


class SessionStub:
    def __init__(self, *, interview, transcript):
        self.interview = interview
        self.transcript = transcript

    async def get(self, model, key, **_kwargs):
        if model is Interview:
            if self.interview and key == self.interview.id:
                return self.interview
            return None
        if model is Transcript:
            if self.transcript and key == self.transcript.interview_id:
                return self.transcript
            return None
        return None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_list_segments_applies_filters_and_pagination():
    interview_id = uuid4()
    user_id = uuid4()
    interview = SimpleNamespace(id=interview_id, user_id=user_id)
    transcript = SimpleNamespace(
        interview_id=interview_id,
        segments=[
            {
                "start": 0,
                "end": 12,
                "speaker": "Interviewer",
                "text": "Tell me about Python.",
                "confidence": 0.9,
            },
            {
                "start": 13,
                "end": 20,
                "speaker": "Candidate",
                "text": "I used Go in production.",
                "confidence": 0.95,
            },
            {
                "start": 21,
                "end": 30,
                "speaker": "Interviewer",
                "text": "And Python for automation.",
                "confidence": 0.8,
            },
        ],
    )
    repository = TranscriptRepository(session=SessionStub(interview=interview, transcript=transcript))

    response = await repository.list_segments(
        interview_id=interview_id,
        user_id=user_id,
        speaker="Interviewer",
        query="python",
        t_from=0,
        t_to=30,
        min_conf=0.85,
        page=1,
        page_size=10,
    )

    assert response.count == 1
    assert len(response.items) == 1
    assert response.items[0].speaker == "Interviewer"
    assert "Python" in response.items[0].text


@pytest.mark.unit
@pytest.mark.asyncio
async def test_export_srt_produces_timestamped_payload():
    interview_id = uuid4()
    user_id = uuid4()
    interview = SimpleNamespace(id=interview_id, user_id=user_id)
    transcript = SimpleNamespace(
        interview_id=interview_id,
        segments=[
            {
                "start": 1.25,
                "end": 2.5,
                "speaker": "Candidate",
                "text": "Answer text",
            }
        ],
    )
    repository = TranscriptRepository(session=SessionStub(interview=interview, transcript=transcript))

    content_type, payload = await repository.export(
        interview_id=interview_id,
        user_id=user_id,
        format="srt",
    )

    assert content_type == "text/plain"
    assert "00:00:01,250 --> 00:00:02,500" in payload
    assert "Answer text" in payload


@pytest.mark.unit
@pytest.mark.asyncio
async def test_export_unsupported_format_returns_400():
    interview_id = uuid4()
    user_id = uuid4()
    interview = SimpleNamespace(id=interview_id, user_id=user_id)
    transcript = SimpleNamespace(interview_id=interview_id, segments=[])
    repository = TranscriptRepository(session=SessionStub(interview=interview, transcript=transcript))

    with pytest.raises(HTTPException) as error:
        await repository.export(
            interview_id=interview_id,
            user_id=user_id,
            format="xml",
        )

    assert error.value.status_code == 400


@pytest.mark.unit
@pytest.mark.asyncio
async def test_list_segments_denies_access_for_foreign_user():
    interview_id = uuid4()
    interview = SimpleNamespace(id=interview_id, user_id=uuid4())
    transcript = SimpleNamespace(interview_id=interview_id, segments=[])
    repository = TranscriptRepository(session=SessionStub(interview=interview, transcript=transcript))

    with pytest.raises(HTTPException) as error:
        await repository.list_segments(
            interview_id=interview_id,
            user_id=uuid4(),
            speaker=None,
            query=None,
            t_from=None,
            t_to=None,
            min_conf=None,
            page=1,
            page_size=50,
        )

    assert error.value.status_code == 404
    assert error.value.detail == "Interview not found"
