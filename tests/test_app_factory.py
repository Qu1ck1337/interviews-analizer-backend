import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.mark.integration
def test_openapi_available():
    app = create_app()
    client = TestClient(app)
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert response.json()["info"]["title"] == "Tech Interview Analyzer API"


@pytest.mark.integration
def test_transcript_routes_in_openapi():
    app = create_app()
    client = TestClient(app)
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/v1/interviews/{interview_id}/transcript" in paths
    assert "/v1/interviews/{interview_id}/transcript/export" in paths
