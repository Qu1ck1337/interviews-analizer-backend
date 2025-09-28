from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


class LLMProvider(Protocol):
    async def analyze(self, *, prompt: str, model: str | None = None) -> dict[str, Any]:
        ...


@dataclass
class StubLLMProvider:
    async def analyze(self, *, prompt: str, model: str | None = None) -> dict[str, Any]:
        return {
            "model": model or "stub",
            "prompt": prompt,
            "analysis": "LLM provider not configured."
        }
