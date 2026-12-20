"""Субагенты: каждый — один запрос к модели с подготовленными данными."""

from __future__ import annotations

import json
import logging
import mimetypes
from datetime import date, datetime, timedelta
from pathlib import Path

from ..llm.base import LLM
from ..llm.yandex import is_refusal
from . import prompts

log = logging.getLogger(__name__)
BIASES = ("long", "short", "neutral")


def _bias(d: dict) -> str:
    b = str(d.get("bias", "neutral")).lower()
    return b if b in BIASES else "neutral"


def _dump(data) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


async def read_screen(llm: LLM, path: str) -> dict:
    mime = mimetypes.guess_type(path)[0] or "image/png"
    raw = await llm.vision_json(prompts.SCREEN, Path(path).read_bytes(), mime)
    levels = []
    for x in raw.get("levels") or []:
        try:
            levels.append(round(float(str(x).replace(",", ".")), 2))
        except ValueError:
            continue
    return {
        "instrument": raw.get("instrument") or None,
        "timeframe": raw.get("timeframe") or None,
        "levels": levels,
        "notes": str(raw.get("notes") or ""),
    }


async def technical(llm: LLM, inputs: dict, user_levels: list[float]) -> dict:
    payload = {**inputs, "user_levels_from_screenshot": user_levels}
    d = await llm.chat_json(prompts.TECHNICAL, _dump(payload))
    d["bias"] = _bias(d)
    return d


async def forts(llm: LLM, inputs: dict) -> dict:
    d = await llm.chat_json(prompts.FORTS, _dump(inputs))
    d["bias"] = _bias(d)
    return d


def _valid_news(items: list, allowed_urls: set[str], today: date) -> list[dict]:
    """Правило плана: новость без ссылки из поиска, без даты или старше 7 дней — выбрасывается."""
    out = []
    for it in items or []:
        url, raw_date = str(it.get("url") or ""), str(it.get("date") or "")
        if url not in allowed_urls:
            continue
        try:
            d = date.fromisoformat(raw_date[:10])
        except ValueError:
            continue
        if not (today - timedelta(days=7) <= d <= today + timedelta(days=1)):
            continue
        impact = str(it.get("impact", "neutral")).lower()
        out.append({"title": str(it.get("title") or "").strip(), "date": d.isoformat(), "url": url,
                    "impact": impact if impact in ("up", "down", "neutral") else "neutral",
                    "priced_in": bool(it.get("priced_in"))})
    return out[:5]


async def news(llm: LLM, now: datetime) -> dict:
    today = now.date()
    found = await llm.web_search(prompts.NEWS_SEARCH.format(today=today.isoformat()))
    if not found.citations or is_refusal(found.text):
        return {"bias": "neutral", "summary": "Поиск не вернул источников.", "items": []}
    sources = "\n".join(f"- {c['url']} — {c.get('title') or ''}" for c in found.citations)
    d = await llm.chat_json(
        prompts.NEWS_STRUCT.format(today=today.isoformat()),
        f"Результат поиска:\n{found.text}\n\nИсточники:\n{sources}",
    )
    items = _valid_news(d.get("items"), {c["url"] for c in found.citations}, today)
    return {"bias": _bias(d) if items else "neutral", "summary": str(d.get("summary") or ""), "items": items}


async def consolidate(llm: LLM, tf: str, tech: dict, forts_d: dict | None, news_d: dict | None,
                      snap: dict, events: list[str]) -> dict:
    payload = {
        "timeframe": tf,
        "market": {k: snap[k] for k in ("last_price", "atr14", "atr_vs_median100", "supports", "resistances")},
        "technical": tech, "forts": forts_d, "news": news_d, "upcoming_events": events,
    }
    return await llm.chat_json(prompts.CONSOLIDATOR, _dump(payload))
