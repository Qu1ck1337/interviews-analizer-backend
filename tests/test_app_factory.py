from fastapi.testclient import TestClient

from app.main import app


def test_openapi_available():
    client = TestClient(app)
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert response.json()["info"]["title"] == "Tech Interview Analyzer API"
