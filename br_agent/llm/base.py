"""Интерфейс языковой модели для агента. Реализации: Яндекс (llm/yandex.py) и фальшивая для тестов."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class SearchResult:
    text: str
    citations: list[dict] = field(default_factory=list)  # [{"url": ..., "title": ...}]


class LLM(Protocol):
    async def chat_json(self, system: str, user: str) -> dict: ...

    async def vision_json(self, prompt: str, image: bytes, mime: str) -> dict: ...

    async def web_search(self, prompt: str) -> SearchResult: ...


class LLMFormatError(ValueError):
    pass


def extract_json(text: str) -> dict:
    """Достаёт JSON-объект из ответа модели: из ```json```-блока или первой пары {...}."""
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    candidates = [fenced.group(1)] if fenced else []
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        candidates.append(text[start : end + 1])
    for c in candidates:
        try:
            data = json.loads(c)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict):
            return data
    raise LLMFormatError(f"модель вернула не JSON: {text[:200]!r}")
