from __future__ import annotations

from fastapi.testclient import TestClient

from app.api import deps
from app.main import app
from app.schemas.public import LearningResource, LearningResourcesResponse


class _StubLearningResourcesRepository:
    async def fetch_resources(self, *, topic: str, limit: int = 5) -> LearningResourcesResponse:
        return LearningResourcesResponse(
            topic=topic,
            items=[
                LearningResource(
                    title="Stub resource",
                    url="https://example.com/resource",
                    summary="stub summary",
                    source="stub",
                    tags=["test"],
                )
            ][:limit],
            degraded=False,
        )


def test_robots_txt_available() -> None:
    client = TestClient(app)
    response = client.get("/robots.txt")
    assert response.status_code == 200
    assert "Sitemap:" in response.text
    assert "Disallow: /app" in response.text


def test_sitemap_available() -> None:
    client = TestClient(app)
    response = client.get("/sitemap.xml")
    assert response.status_code == 200
    assert "<urlset" in response.text
    assert "<loc>" in response.text


def test_public_deprecated_route_returns_gone() -> None:
    client = TestClient(app)
    response = client.get("/v1/public/deprecated-resources")
    assert response.status_code == 410


def test_public_learning_resources_works_with_override() -> None:
    client = TestClient(app)
    app.dependency_overrides[deps.get_learning_resources_repository] = lambda: _StubLearningResourcesRepository()
    try:
        response = client.get("/v1/public/learning-resources", params={"topic": "python", "limit": 1})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    data = response.json()
    assert data["topic"] == "python"
    assert len(data["items"]) == 1
