"""Yandex AI Studio через OpenAI-совместимый API.

Сведения из документации (по выдержкам, страницы aistudio.yandex.ru из среды разработки
не открывались): адрес https://ai.api.cloud.yandex.net/v1, заголовки
`Authorization: Api-Key <ключ>` и `OpenAI-Project: <каталог>`, модель `gpt://<каталог>/<модель>`,
картинки — `image_url` с data-URL, веб-поиск — Responses API с инструментом `web_search`.
"""

from __future__ import annotations

import base64
import logging
import os
from dataclasses import dataclass

from openai import AsyncOpenAI

from .base import LLMFormatError, SearchResult, extract_json

log = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://ai.api.cloud.yandex.net/v1"


@dataclass(frozen=True)
class YandexSettings:
    api_key: str
    folder_id: str
    # Проверено на живом API 20.12.2026: qwen3.6 и qwen4 читают графики; yandexgpt-5.1 картинку
    # молча игнорирует и возвращает пустые поля; aliceai-llm на картинке падает с ошибкой 500.
    text_model: str = "qwen4-35b-a3b/latest"
    vision_model: str | None = "qwen3.6-35b-a3b/latest"
    # поиск: aliceai стабильнее держится последних дней; yandexgpt-5.1 — запасная. Обе отказываются
    # отвечать на запросы со словами «санкции», «геополитика» — промпт поиска нейтральный.
    search_model: str | None = "aliceai-llm/latest"
    search_fallback_model: str | None = "yandexgpt-5.1/latest"
    base_url: str = DEFAULT_BASE_URL

    @classmethod
    def from_env(cls) -> "YandexSettings | None":
        key, folder = os.environ.get("YANDEX_API_KEY"), os.environ.get("YANDEX_FOLDER_ID")
        if not key or not folder:
            return None
        return cls(
            api_key=key,
            folder_id=folder,
            text_model=os.environ.get("YANDEX_TEXT_MODEL") or cls.text_model,
            vision_model=os.environ.get("YANDEX_VISION_MODEL") or cls.vision_model,
            search_model=os.environ.get("YANDEX_SEARCH_MODEL") or cls.search_model,
            base_url=os.environ.get("YANDEX_BASE_URL") or DEFAULT_BASE_URL,
        )


REFUSALS = ("не могу обсуждать", "давайте поговорим о чём-нибудь")


def is_refusal(text: str) -> bool:
    t = text.lower()
    return any(r in t for r in REFUSALS)


class YandexLLM:
    def __init__(self, settings: YandexSettings, timeout: float = 90.0):
        self.s = settings
        self._client = AsyncOpenAI(
            api_key=settings.api_key,
            base_url=settings.base_url,
            timeout=timeout,
            max_retries=2,
            default_headers={"Authorization": f"Api-Key {settings.api_key}", "OpenAI-Project": settings.folder_id},
        )

    def _uri(self, model: str) -> str:
        return model if model.startswith("gpt://") else f"gpt://{self.s.folder_id}/{model}"

    @property
    def can_read_images(self) -> bool:
        return bool(self.s.vision_model)

    async def _complete_json(self, model: str, messages: list[dict]) -> dict:
        """Запрос с одной повторной попыткой, если модель ответила не JSON."""
        for attempt in (1, 2):
            resp = await self._client.chat.completions.create(model=self._uri(model), messages=messages, temperature=0.2)
            text = resp.choices[0].message.content or ""
            try:
                return extract_json(text)
            except LLMFormatError:
                if attempt == 2:
                    raise
                log.warning("ответ не JSON, повтор")
                messages = [*messages, {"role": "assistant", "content": text},
                            {"role": "user", "content": "Верни ответ строго одним JSON-объектом без пояснений."}]
        raise AssertionError("недостижимо")

    async def chat_json(self, system: str, user: str) -> dict:
        return await self._complete_json(self.s.text_model, [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ])

    async def vision_json(self, prompt: str, image: bytes, mime: str) -> dict:
        if not self.s.vision_model:
            raise RuntimeError("не задана модель для изображений (YANDEX_VISION_MODEL)")
        url = f"data:{mime};base64,{base64.b64encode(image).decode()}"
        return await self._complete_json(self.s.vision_model, [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": url}},
        ]}])

    async def web_search(self, prompt: str) -> SearchResult:
        result = await self._search(self.s.search_model or self.s.text_model, prompt)
        if (not result.citations or is_refusal(result.text)) and self.s.search_fallback_model:
            log.warning("поиск без источников или отказ, пробую запасную модель")
            result = await self._search(self.s.search_fallback_model, prompt)
        return result

    async def _search(self, model: str, prompt: str) -> SearchResult:
        resp = await self._client.responses.create(
            model=self._uri(model),
            input=prompt,
            tools=[{"type": "web_search"}],
            temperature=0.2,
        )
        citations: list[dict] = []
        for item in getattr(resp, "output", []) or []:
            for part in getattr(item, "content", None) or []:
                for ann in getattr(part, "annotations", None) or []:
                    url = getattr(ann, "url", None)
                    if url:
                        citations.append({"url": url, "title": getattr(ann, "title", None)})
        return SearchResult(text=getattr(resp, "output_text", "") or "", citations=citations)
