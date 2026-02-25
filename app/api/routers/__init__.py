from __future__ import annotations

from fastapi import APIRouter, FastAPI

from app.core.config import settings

from . import admin, auth, interviews, jobs, public, qa, reports, seo, uploads


def get_api_router() -> APIRouter:
    router = APIRouter(prefix=settings.api_prefix)
    router.include_router(auth.router, tags=["Auth"])
    router.include_router(uploads.router, tags=["Uploads"])
    router.include_router(interviews.router, tags=["Interviews"])
    router.include_router(jobs.router, tags=["Jobs"])
    router.include_router(qa.router, tags=["Reports"])
    router.include_router(reports.router, tags=["Reports"])
    router.include_router(admin.router, tags=["Admin"])
    router.include_router(public.router)
    return router


def register_routers(app: FastAPI) -> None:
    app.include_router(seo.router)
    app.include_router(get_api_router())


__all__ = ["register_routers", "get_api_router"]
