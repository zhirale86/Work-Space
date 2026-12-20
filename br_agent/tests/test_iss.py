"""Клиент ISS на сохранённых живых ответах (tests/fixtures, декабрь 2026)."""

import json
from datetime import date
from pathlib import Path

import httpx
import pytest

from br_agent.data.iss import IssClient, IssError

FX = Path(__file__).parent / "fixtures"


def client_for(routes: dict[str, str], seen: list | None = None) -> IssClient:
    """routes: фрагмент пути → файл фикстуры. Неизвестный путь — ошибка теста."""

    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request.url)
        for fragment, name in routes.items():
            if fragment in request.url.path:
                return httpx.Response(200, json=json.loads((FX / name).read_text(encoding="utf-8")))
        raise AssertionError(f"неожиданный запрос {request.url}")

    return IssClient(transport=httpx.MockTransport(handler))


def test_active_contracts_only_br_sorted():
    df = client_for({"forts/securities.json": "securities.json"}).active_contracts()
    assert set(df["ASSETCODE"]) == {"BR"}
    assert list(df["LASTTRADEDATE"]) == sorted(df["LASTTRADEDATE"])
    assert df.iloc[0]["SECID"] == "BRF7"


def test_contract_and_decade_reuse():
    c = client_for({"securities/BRZ6": "desc_BRZ6.json"}).contract(2026, 12)
    assert c.secid == "BRZ6" and c.last_trade_date == date(2026, 12, 1)
    # по коду BRZ9 ISS отдаёт BR-12.19 — для 2029 года такого контракта ещё нет
    assert client_for({"securities/BRZ9": "desc_missing.json"}).contract(2029, 12) is None


def test_candles_parsed_and_single_page():
    seen = []
    df = client_for({"candles": "candles_BRF7.json"}, seen).candles("BRF7", 60, date(2026, 12, 18), date(2026, 12, 18))
    assert len(seen) == 1  # меньше 500 свечей — вторая страница не запрашивается
    assert list(df.columns) == ["open", "high", "low", "close", "volume"]
    assert df.index.is_monotonic_increasing and str(df.index[0]) == "2026-12-18 06:00:00"
    assert (df["high"] >= df[["open", "close"]].max(axis=1)).all()


def test_candles_pagination():
    page = json.loads((FX / "candles_BRF7.json").read_text())
    rows = page["candles"]["data"]
    calls = []

    def handler(request):
        start = int(request.url.params.get("start", 0))
        calls.append(start)
        # первая страница — 500 одинаковых по формату строк со сдвигом времени, вторая — короткая
        n = 500 if start == 0 else 3
        data = []
        for i in range(n):
            r = list(rows[0])
            r[6] = f"2026-12-{1 + (start + i) // 600:02d} {((start + i) // 60) % 10:02d}:{(start + i) % 60:02d}:00"
            data.append(r)
        return httpx.Response(200, json={"candles": {"columns": page["candles"]["columns"], "data": data}})

    df = IssClient(transport=httpx.MockTransport(handler)).candles("BRF7", 1, date(2026, 12, 1))
    assert calls == [0, 500]
    assert len(df) == 503


def test_daily_history_open_interest():
    df = client_for({"history": "history_BRF7.json"}).daily_history("BRF7", date(2026, 12, 16))
    assert {"close", "settle", "volume", "open_interest"} <= set(df.columns)
    assert df["open_interest"].iloc[-1] > 0


def test_usd_rub():
    s = client_for({"USD/RUB": "usdrub.json"}).usd_rub(date(2026, 12, 17))
    assert 50 < s.iloc[-1] < 200


def test_open_interest_groups_and_free_limit():
    df = client_for({"futoi": "futoi.json"}).open_interest_groups(date(2026, 12, 3), date(2026, 12, 3))
    assert set(df["clgroup"]) == {"FIZ", "YUR"}
    with pytest.raises(IssError, match="14 days"):
        client_for({"futoi": "futoi_err.json"}).open_interest_groups(date(2026, 12, 18), date(2026, 12, 18))
