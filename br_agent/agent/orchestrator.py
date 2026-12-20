"""Оркестратор: данные → субагенты параллельно → консолидатор → риск-модуль → отчёт."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime

from ..bot.market import Market
from ..bot.storage import UserSettings
from ..llm.base import LLM
from . import agents, risk
from .events import MSK, upcoming
from .inputs import forts_inputs, technical_inputs

log = logging.getLogger(__name__)
Progress = Callable[[str], Awaitable[None]]


@dataclass
class Analysis:
    tf: str
    snap: dict
    screen: dict | None
    technical: dict
    forts: dict | None
    news: dict | None
    plan: risk.TradePlan
    consolidator: dict
    risk: risk.RiskDecision
    events: list = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def journal(self) -> dict:
        r = self.risk
        return {
            "tf": self.tf, "snapshot": self.snap, "screen": self.screen, "technical": self.technical,
            "forts": self.forts, "news": self.news, "consolidator": self.consolidator,
            "risk": {"trade": r.trade, "reasons": r.reasons, "risk_pct": r.risk_pct, "rr": r.rr,
                     "contracts": r.size.contracts if r.size else None},
            "errors": self.errors,
        }


async def _safe(name: str, coro, errors: list[str]):
    try:
        return await coro
    except Exception as exc:
        log.exception("субагент %s упал", name)
        errors.append(f"{name}: {type(exc).__name__}")
        return None


async def analyze(llm: LLM, market: Market, tf: str, user: UserSettings, screenshot: str | None,
                  progress: Progress | None = None, now: datetime | None = None) -> Analysis:
    now = now or datetime.now(MSK)
    errors: list[str] = []

    async def say(text: str) -> None:
        if progress:
            try:
                await progress(text)
            except Exception:  # обновление статуса не должно ронять анализ
                pass

    await say("Загружаю данные Мосбиржи…")
    tech_in = await asyncio.to_thread(technical_inputs, market, tf)
    snap = tech_in["selected"]
    contract = snap["contract"]
    spec = await asyncio.to_thread(market.spec, contract)
    expiry = await asyncio.to_thread(_expiry, market, contract)
    events = upcoming(now, 48, expiry, contract)
    event_lines = [f"{e.title}: {e.when:%d.%m %H:%M} МСК" for e in events]

    await say("Читаю скрин, считаю технику, FORTS и ищу новости…")
    screen = await _safe("скрин", agents.read_screen(llm, screenshot), errors) if screenshot else None
    user_levels = screen["levels"] if screen else []
    forts_in = await asyncio.to_thread(_safe_sync, forts_inputs, market, contract)
    tech, forts_d, news_d = await asyncio.gather(
        _safe("техника", agents.technical(llm, tech_in, user_levels), errors),
        _safe("FORTS", agents.forts(llm, forts_in), errors) if forts_in else _none(),
        _safe("новости", agents.news(llm, now), errors),
    )
    if tech is None:
        raise RuntimeError("технический субагент не ответил — без него анализ не делается")

    await say("Свожу выводы и проверяю риск…")
    cons = await agents.consolidate(llm, tf, tech, forts_d, news_d, snap, event_lines)
    plan = risk.TradePlan.from_llm(cons)
    biases = {"техника": tech["bias"]}
    if forts_d:
        biases["FORTS"] = forts_d["bias"]
    if news_d:
        biases["новости"] = news_d["bias"]
    decision = risk.evaluate(plan, snap["last_price"], snap["atr14"], snap["atr_vs_median100"],
                             biases, events, now, user, spec)
    return Analysis(tf, snap, screen, tech, forts_d, news_d, plan, cons, decision, events, errors)


async def _none():
    return None


def _safe_sync(fn, *args):
    try:
        return fn(*args)
    except Exception:
        log.exception("сбор данных %s упал", fn.__name__)
        return None


def _expiry(market: Market, contract: str):
    df = market.iss().active_contracts()
    row = df[df["SECID"] == contract]
    return row.iloc[0]["LASTTRADEDATE"] if not row.empty else None
