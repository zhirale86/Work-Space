from datetime import date, datetime

import pytest

from br_agent.agent import agents
from br_agent.agent.events import MSK, Event, upcoming
from br_agent.agent.orchestrator import analyze
from br_agent.agent.report import render
from br_agent.agent.risk import TradePlan, evaluate
from br_agent.bot.sizing import ContractSpec
from br_agent.bot.storage import Storage
from br_agent.tests.fakes import FakeLLM, fake_market

SPEC = ContractSpec("BRF7", 0.01, 8.34458, 15997.81)
NOW = datetime(2026, 12, 20, 21, 0, tzinfo=MSK)  # воскресенье


def user(deposit=300_000):
    db = Storage(":memory:")
    db.get_user(1)
    if deposit:
        db.set_setting(1, "deposit", deposit)
    return db.get_user(1)


# --- календарь ---

def test_upcoming_events_winter_time():
    ev = upcoming(NOW, 72)
    titles = [(e.title, e.when.strftime("%a %H:%M")) for e in ev]
    # зимой Нью-Йорк UTC−5: API 16:30 → 00:30 МСК среды, EIA 10:30 → 18:30 МСК
    assert ("Запасы нефти API (США)", "Wed 00:30") in titles
    assert ("Запасы нефти EIA (США)", "Wed 18:30") in titles


def test_upcoming_events_summer_time_and_expiry():
    summer = datetime(2026, 7, 6, 9, 0, tzinfo=MSK)  # понедельник
    ev = upcoming(summer, 72, expiry=date(2026, 7, 8), contract="BRN6")
    whens = {e.title: e.when.strftime("%a %H:%M") for e in ev}
    assert whens["Запасы нефти EIA (США)"] == "Wed 17:30"  # летом UTC−4
    assert "Экспирация BRN6" in whens


# --- риск-модуль ---

PLAN = TradePlan("long", 90.5, 90.7, 90.0, [91.6, 92.4], "medium", "ниже 90")


def test_risk_base_when_all_agree():
    r = evaluate(PLAN, 90.6, 0.2, 1.0, {"техника": "long"}, [], NOW, user(), SPEC)
    assert r.trade and r.risk_pct == 1.0 and r.reasons == []
    assert r.rr == [1.67, 3.0] and r.stop_atr == 3.0
    assert r.size.contracts == 5  # 60 шагов × 8,34 = 500,7 ₽; 3 000 ₽ → 5; ГО 30% → 5


def test_risk_halved_on_conflict_event_and_volatility():
    ev = [Event(datetime(2026, 12, 21, 18, 30, tzinfo=MSK), "Запасы нефти EIA (США)")]
    r = evaluate(PLAN, 90.6, 0.2, 1.8, {"техника": "long", "FORTS": "short"}, ev, NOW, user(), SPEC)
    assert r.trade and r.risk_pct == 0.5
    assert len(r.reasons) == 3 and "FORTS" in r.reasons[0]


@pytest.mark.parametrize("plan,why", [
    (TradePlan("none"), "не видит"),
    (TradePlan("long", 90.5, 90.5, 90.8, [91.6]), "стоп с неправильной"),
    (TradePlan("short", 90.5, 90.5, 91.0, [92.0]), "цели с неправильной"),
    (TradePlan("long", 90.5, 90.5, 90.0, [90.9]), "ниже 1.5"),
    (TradePlan("long", 90.5, None, None, []), "нет входа"),
])
def test_risk_no_trade(plan, why):
    r = evaluate(plan, 90.6, 0.2, 1.0, {}, [], NOW, user(), SPEC)
    assert not r.trade and why in r.reasons[0]


def test_risk_zero_contracts_and_missing_deposit():
    wide = TradePlan("long", 90.5, 90.5, 80.0, [110.0], "high")
    r = evaluate(wide, 90.6, 0.2, 1.0, {}, [], NOW, user(50_000), SPEC)
    assert not r.trade and "0 контрактов" in r.reasons[-1]
    r = evaluate(PLAN, 90.6, 0.2, 1.0, {}, [], NOW, user(None), SPEC)
    assert r.trade and r.needs_deposit and r.size is None


def test_plan_from_llm_tolerates_garbage():
    p = TradePlan.from_llm({"decision": "BUY", "entry_from": "90,5", "targets": ["91", None, "x"]})
    assert p.decision == "none" and p.entry_from == 90.5 and p.targets == [91.0]


# --- субагенты ---

async def test_news_drops_unlinked_and_old_items():
    d = await agents.news(FakeLLM(), NOW)
    assert [i["url"] for i in d["items"]] == ["https://example.com/eia"]


async def test_read_screen_parses_levels():
    d = await agents.read_screen(FakeLLM(), __file__)
    assert d["levels"] == [91.2, 89.4]


# --- оркестратор и отчёт ---

async def test_full_analysis_with_fakes():
    llm, steps = FakeLLM(), []

    async def progress(t):
        steps.append(t)

    a = await analyze(llm, fake_market(), "H1", user(), __file__, progress, now=NOW)
    assert len(steps) == 3
    assert {"screen", "technical", "forts", "search", "news", "consolidator"} <= set(llm.calls)
    assert a.forts is not None and a.risk.trade and a.risk.size.contracts > 0
    text = render(a)
    assert "ИТОГ: ЛОНГ от 90,50–90,70" in text and "Ваши уровни со скрина: 91,20, 89,40" in text
    assert "example.com/eia" in text and "fake.example" not in text
    assert a.journal()["risk"]["trade"] is True


async def test_analysis_survives_failed_subagent_and_escapes_html():
    llm = FakeLLM(decision={"decision": "none", "reasoning": "<script>x</script>", "invalidation": "ждать 91"}, fail={"forts"})
    a = await analyze(llm, fake_market(), "H1", user(), None, now=NOW)
    text = render(a)
    assert "СДЕЛКИ НЕТ" in text and "Чего ждать: ждать 91" in text
    assert "<script>" not in text and "&lt;script&gt;" in text
    assert "FORTS: RuntimeError" in text


async def test_analysis_fails_without_technical():
    with pytest.raises(RuntimeError):
        await analyze(FakeLLM(fail={"technical"}), fake_market(), "H1", user(), None, now=NOW)
