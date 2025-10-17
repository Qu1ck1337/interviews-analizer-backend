from __future__ import annotations

from fastapi import FastAPI

from app.api.routers import register_routers
from app.core.config import settings
from app.core.logging import configure_logging


def create_app() -> FastAPI:
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version=settings.api_version,
        description="REST API для веб-сервиса анализа технических собеседований.",
        docs_url=settings.docs_url,
        redoc_url=settings.redoc_url,
        openapi_url=settings.openapi_url,
        swagger_ui_parameters={"persistAuthorization": True},
    )

    register_routers(app)

    return app


app = create_app()
