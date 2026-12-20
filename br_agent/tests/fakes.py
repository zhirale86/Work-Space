"""Подменные модель и биржа для тестов агента."""

from datetime import date

import pandas as pd

from br_agent.agent import prompts
from br_agent.bot.market import Market
from br_agent.data.continuous import Contract
from br_agent.llm.base import SearchResult
from br_agent.tests.conftest import make_bars


class FakeLLM:
    def __init__(self, decision=None, fail=()):
        self.decision = decision or {
            "decision": "long", "entry_from": 90.5, "entry_to": 90.7, "stop": 90.0, "targets": [91.6, 92.4],
            "invalidation": "закрытие H1 ниже 90,00", "confidence": "medium", "contradictions": "",
            "reasoning": "Тренд вверх, откат к поддержке.",
        }
        self.fail = set(fail)
        self.calls = []

    async def chat_json(self, system, user):
        name = {prompts.TECHNICAL: "technical", prompts.FORTS: "forts", prompts.CONSOLIDATOR: "consolidator"}.get(system, "news")
        self.calls.append(name)
        if name in self.fail:
            raise RuntimeError(f"{name} недоступен")
        if name == "technical":
            return {"bias": "long", "summary": "Цена выше EMA, структура вверх.", "scenarios": [], "key_levels": [90.2],
                    "user_levels_comment": "91,20 совпадает с сопротивлением"}
        if name == "forts":
            return {"bias": "neutral", "summary": "ОИ без изменений."}
        if name == "consolidator":
            return self.decision
        return {"bias": "long", "summary": "Запасы снизились.", "items": [
            {"title": "Запасы EIA −2 млн", "date": "2026-12-17", "url": "https://example.com/eia", "impact": "up", "priced_in": True},
            {"title": "Выдуманная новость", "date": "2026-12-18", "url": "https://fake.example/none", "impact": "down"},
            {"title": "Старая новость", "date": "2025-03-06", "url": "https://example.com/old", "impact": "down"},
        ]}

    async def vision_json(self, prompt, image, mime):
        self.calls.append("screen")
        return {"instrument": "BRF7", "timeframe": "H1", "levels": ["91,20", 89.4, "abc"], "notes": ""}

    async def web_search(self, prompt):
        self.calls.append("search")
        return SearchResult("Запасы нефти снизились…", [{"url": "https://example.com/eia"}, {"url": "https://example.com/old"}])


class FakeIss:
    def active_contracts(self):
        return pd.DataFrame([
            {"SECID": "BRF7", "LASTTRADEDATE": date(2027, 1, 4), "MINSTEP": 0.01, "STEPPRICE": 8.34458, "INITIALMARGIN": 15997.81, "PREVSETTLEPRICE": 90.3},
            {"SECID": "BRG7", "LASTTRADEDATE": date(2027, 2, 1), "MINSTEP": 0.01, "STEPPRICE": 8.34458, "INITIALMARGIN": 17720.57, "PREVSETTLEPRICE": 88.4},
        ])

    def contracts_between(self, start, end):
        return [Contract("BRF7", date(2027, 1, 4))]

    def daily_history(self, code, start):
        idx = pd.date_range("2026-11-20", periods=21, freq="B")
        return pd.DataFrame({"close": [88 + i * 0.1 for i in range(21)], "settle": 0.0, "volume": 1.0,
                             "open_interest": [400_000 - i * 1000 for i in range(21)]}, index=idx)

    def usd_rub(self, start):
        return pd.Series([83.0, 83.4], index=pd.to_datetime(["2026-12-10", "2026-12-18"]))

    def open_interest_groups(self, start, end):
        raise RuntimeError("Free users can't receive data for the last 14 days")


def fake_market():
    def series(tf):
        df = make_bars([88.0 + i * 0.01 + ((i % 20) - 10) * 0.03 for i in range(300)], start="2026-12-01 07:00")
        df["contract"] = "BRF7"
        return df

    iss = FakeIss()
    m = Market(series_fn=series, specs_fn=iss.active_contracts)
    m.iss = lambda: iss
    return m
