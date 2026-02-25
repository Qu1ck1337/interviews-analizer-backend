from __future__ import annotations

from functools import lru_cache

from fastapi import Depends, HTTPException, Request, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, settings
from app.db import models
from app.db.session import get_db_session
from app.integrations.broker import BrokerClient
from app.integrations.learning_resources import InMemoryRateLimiter, LearningResourcesClient
from app.integrations.storage import StorageClient
from app.repositories.admin import AdminRepository
from app.repositories.auth import AuthRepository
from app.repositories.interviews import InterviewsRepository
from app.repositories.jobs import JobsRepository
from app.repositories.learning_resources import LearningResourcesRepository
from app.repositories.qa import QARepository
from app.repositories.reports import ReportsRepository
from app.repositories.transcript import TranscriptRepository
from app.repositories.uploads import UploadsRepository


async def get_settings() -> Settings:
    return settings


@lru_cache
def _broker_client_factory() -> BrokerClient:
    from app.integrations.broker import CeleryBroker

    return CeleryBroker()


async def get_broker() -> BrokerClient:
    return _broker_client_factory()


@lru_cache
def _storage_client_factory() -> StorageClient:
    from app.integrations.s3 import S3StorageClient

    return S3StorageClient()


async def get_storage_client() -> StorageClient:
    return _storage_client_factory()


@lru_cache
def _learning_resources_client_factory() -> LearningResourcesClient:
    limiter = InMemoryRateLimiter(max_calls=settings.external_api_rate_limit_per_min)
    return LearningResourcesClient(limiter=limiter)


async def get_learning_resources_client() -> LearningResourcesClient:
    return _learning_resources_client_factory()


async def get_auth_repository(session: AsyncSession = Depends(get_db_session)) -> AuthRepository:
    return AuthRepository(session=session)


async def get_uploads_repository(
    session: AsyncSession = Depends(get_db_session),
    storage: StorageClient = Depends(get_storage_client),
) -> UploadsRepository:
    return UploadsRepository(session=session, storage=storage)


async def get_interviews_repository(
    session: AsyncSession = Depends(get_db_session),
    broker: BrokerClient = Depends(get_broker),
    storage: StorageClient = Depends(get_storage_client),
) -> InterviewsRepository:
    return InterviewsRepository(session=session, broker=broker, storage=storage)


async def get_jobs_repository(
    session: AsyncSession = Depends(get_db_session),
) -> JobsRepository:
    return JobsRepository(session=session)


async def get_transcript_repository(
    session: AsyncSession = Depends(get_db_session),
) -> TranscriptRepository:
    return TranscriptRepository(session=session)


async def get_qa_repository(
    session: AsyncSession = Depends(get_db_session),
) -> QARepository:
    return QARepository(session=session)


async def get_reports_repository(
    session: AsyncSession = Depends(get_db_session),
) -> ReportsRepository:
    return ReportsRepository(session=session)


async def get_admin_repository(
    session: AsyncSession = Depends(get_db_session),
) -> AdminRepository:
    return AdminRepository(session=session)


async def get_learning_resources_repository(
    client: LearningResourcesClient = Depends(get_learning_resources_client),
) -> LearningResourcesRepository:
    return LearningResourcesRepository(client=client)


bearer_scheme = HTTPBearer(auto_error=False)

async def _extract_token(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
) -> str:
    token: str | None = None
    if settings.use_cookie_auth:
        token = request.cookies.get("access_token")
    if not token and credentials:
        token = credentials.credentials
    if not token:
        authorization = request.headers.get("Authorization")
        if authorization:
            scheme, _, param = authorization.partition(" ")
            if scheme.lower() == "bearer" and param:
                token = param
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    return token


async def get_current_user(
    token: str = Depends(_extract_token),
    auth_repository: AuthRepository = Depends(get_auth_repository),
) -> models.User:
    return await auth_repository.decode_token(token)


async def get_current_user_schema(
    user: models.User = Depends(get_current_user),
) -> "app.schemas.user.User":
    from app.schemas.user import User as UserSchema

    return UserSchema.model_validate(user, from_attributes=True)
