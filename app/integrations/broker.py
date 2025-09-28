from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from celery import Celery

from app.core.config import settings


class BrokerClient:
    async def enqueue(self, task_name: str, *, payload: dict[str, Any]) -> str:
        raise NotImplementedError


@dataclass
class CeleryBroker(BrokerClient):
    _celery: Celery | None = field(default=None, init=False, repr=False)

    def _get_client(self) -> Celery:
        if self._celery is None:
            self._celery = Celery(
                "interview_analyzer", broker=settings.broker_url, backend=settings.result_backend
            )
        return self._celery

    async def enqueue(self, task_name: str, *, payload: dict[str, Any]) -> str:
        client = self._get_client()
        async_result = client.send_task(task_name, kwargs=payload)
        return async_result.id
