import pytest

from br_agent.bot import formatting as fmt
from br_agent.bot.config import parse_ids
from br_agent.bot.market import Market
from br_agent.bot.sizing import ContractSpec, position_size
from br_agent.bot.storage import Storage
from br_agent.tests.conftest import make_bars

SPEC = ContractSpec("BRF7", min_step=0.01, step_price=8.34458, initial_margin=15997.81)


def test_size_limited_by_risk():
    # стоп 0,60 = 60 шагов × 8,34 ₽ = 500,67 ₽ на контракт; 1% от 300 000 = 3 000 ₽ → 5 контрактов
    r = position_size(90.50, 89.90, 300_000, 1.0, 10, 30, SPEC)
    assert r.direction == "long" and r.stop_steps == 60
    assert r.by_risk == 5 and r.by_margin == 5 and r.contracts == 5
    assert r.limited_by == "risk"
    assert r.total_risk == pytest.approx(5 * 60 * 8.34458)


def test_size_limited_by_margin_and_limit():
    r = position_size(90.0, 90.10, 300_000, 5.0, 10, 30, SPEC)  # шорт, узкий стоп
    assert r.direction == "short" and r.limited_by == "margin" and r.contracts == 5
    r = position_size(90.0, 90.10, 3_000_000, 5.0, 3, 100, SPEC)
    assert r.limited_by == "limit" and r.contracts == 3


def test_size_zero_when_stop_too_wide():
    r = position_size(90.0, 80.0, 100_000, 0.5, 10, 30, SPEC)
    assert r.contracts == 0 and r.limited_by == "risk"
    assert "Сделку не открывать" in fmt.size_text(90.0, 80.0, r, SPEC, Storage(":memory:").get_user(1))


def test_size_rejects_stop_equal_entry():
    with pytest.raises(ValueError):
        position_size(90.0, 90.0, 100_000, 1, 10, 30, SPEC)


def test_parse_ids():
    assert parse_ids("111, 222 333") == {111, 222, 333}
    assert parse_ids("") == frozenset()
    with pytest.raises(ValueError):
        parse_ids("111, @nastya")


def test_storage_defaults_limits_and_requests():
    db = Storage(":memory:")
    u = db.get_user(5, "Анастасия")
    assert u.deposit is None and u.risk_pct == 1.0 and u.name == "Анастасия"
    db.set_setting(5, "deposit", 250_000)
    db.set_setting(5, "max_contracts", 4.0)
    assert db.get_user(5).deposit == 250_000 and db.get_user(5).max_contracts == 4
    with pytest.raises(ValueError):
        db.set_setting(5, "risk_pct", 20)
    with pytest.raises(KeyError):
        db.set_setting(5, "id; DROP TABLE users", 1)
    rid = db.add_request(5, "/x.png")
    db.finish_request(rid, "H1", {"a": 1})
    row = db.get_request(rid)
    assert row["status"] == "done" and row["timeframe"] == "H1"


def test_num_format():
    assert fmt.num(1234567.891) == "1 234 567,89"
    assert fmt.num(None) == "—"


def test_market_cache_ttl():
    calls, now = [], [0.0]

    def series(tf):
        calls.append(tf)
        df = make_bars([90.0 + i * 0.01 for i in range(300)])
        df["contract"] = "BRF7"
        return df

    m = Market(series_fn=series, specs_fn=lambda: None, clock=lambda: now[0])
    m.series("H1"); m.series("H1")
    assert calls == ["H1"]
    now[0] = 121
    m.series("H1")
    assert calls == ["H1", "H1"]


def test_pct_sign():
    assert fmt.pct(6.7) == "+6,70%" and fmt.pct(-0.14) == "−0,14%" and fmt.pct(0) == "0,00%"


def test_env_file_with_bom(tmp_path, monkeypatch):
    from br_agent.bot.config import load_env_file
    p = tmp_path / ".env"
    p.write_bytes("\ufeffBOT_TOKEN_TEST=abc\r\nALLOWED_TEST=1, 2\r\n".encode("utf-8"))
    monkeypatch.delenv("BOT_TOKEN_TEST", raising=False)
    monkeypatch.delenv("ALLOWED_TEST", raising=False)
    load_env_file(p)
    import os
    assert os.environ["BOT_TOKEN_TEST"] == "abc" and os.environ["ALLOWED_TEST"] == "1, 2"
