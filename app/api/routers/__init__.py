from __future__ import annotations

from fastapi import APIRouter, FastAPI

from app.core.config import settings

from . import admin, analysis, auth, interviews, jobs, qa, reports, transcript, uploads


def get_api_router() -> APIRouter:
    router = APIRouter(prefix=settings.api_prefix)
    router.include_router(auth.router, tags=["Auth"])
    router.include_router(uploads.router, tags=["Uploads"])
    router.include_router(interviews.router, tags=["Interviews"])
    router.include_router(jobs.router, tags=["Jobs"])
    router.include_router(transcript.router, tags=["Transcript"])
    router.include_router(qa.router, tags=["QA"])
    router.include_router(analysis.router, tags=["Analysis"])
    router.include_router(reports.router, tags=["Reports"])
    router.include_router(admin.router, tags=["Admin"])
    return router


def register_routers(app: FastAPI) -> None:
    app.include_router(get_api_router())


__all__ = ["register_routers", "get_api_router"]
