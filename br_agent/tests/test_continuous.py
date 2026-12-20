from datetime import date

import pandas as pd
import pytest

from br_agent.data.continuous import Contract, build_continuous, roll_timestamp
from br_agent.tests.conftest import make_bars


def _two_contracts():
    # старый контракт торгуется на 2.0 дешевле нового весь период
    base = [90 + 0.1 * i for i in range(24 * 20)]
    old = make_bars(base, start="2026-11-02", freq="1h")
    new = make_bars([p + 2.0 for p in base], start="2026-11-02", freq="1h")
    contracts = [Contract("BRZ6", date(2026, 11, 20)), Contract("BRF7", date(2026, 12, 18))]
    return {"BRZ6": old, "BRF7": new}, contracts


def test_roll_timestamp_is_business_days_before_expiry():
    assert roll_timestamp(Contract("BRZ6", date(2026, 11, 20)), 5) == pd.Timestamp("2026-11-13")


def test_additive_adjustment_removes_gap_and_keeps_last_segment_real():
    candles, contracts = _two_contracts()
    cont = build_continuous(candles, contracts, days_before=5, adjust="additive")
    roll = pd.Timestamp("2026-11-13")

    assert set(cont.loc[cont.index < roll, "contract"]) == {"BRZ6"}
    assert set(cont.loc[cont.index >= roll, "contract"]) == {"BRF7"}
    # последний сегмент — реальные цены нового контракта
    after = cont[cont.index >= roll]
    pd.testing.assert_series_equal(after["close"], candles["BRF7"].loc[after.index, "close"], check_names=False)
    # на стыке нет скачка: шаг такой же, как внутри ряда (0.1)
    before_last = cont[cont.index < roll]["close"].iloc[-1]
    assert abs(after["close"].iloc[0] - before_last - 0.1) < 1e-9
    # сырые цены старого контракта сохранены
    assert abs(cont[cont.index < roll]["raw_close"].iloc[-1] - (before_last - 2.0)) < 1e-9


def test_without_adjustment_gap_stays():
    candles, contracts = _two_contracts()
    cont = build_continuous(candles, contracts, days_before=5, adjust="none")
    roll = pd.Timestamp("2026-11-13")
    jump = cont[cont.index >= roll]["close"].iloc[0] - cont[cont.index < roll]["close"].iloc[-1]
    assert abs(jump - 2.1) < 1e-9


def test_three_contracts_accumulate_shift():
    base = [80 + 0.05 * i for i in range(24 * 45)]
    a = make_bars(base, start="2026-10-01", freq="1h")
    b = make_bars([p + 1 for p in base], start="2026-10-01", freq="1h")
    c = make_bars([p + 3 for p in base], start="2026-10-01", freq="1h")
    contracts = [Contract("BRX6", date(2026, 10, 20)), Contract("BRZ6", date(2026, 11, 10)), Contract("BRF7", date(2026, 12, 18))]
    cont = build_continuous({"BRX6": a, "BRZ6": b, "BRF7": c}, contracts, days_before=3, adjust="additive")
    # весь ряд должен совпасть с ценами последнего контракта (сдвиг 1 + 2 = 3)
    pd.testing.assert_series_equal(cont["close"], c.loc[cont.index, "close"], check_names=False)


def test_ratio_adjustment_keeps_percent_changes():
    # новый контракт на 10% дешевле старого (бэквордация)
    base = [100 * 1.001 ** i for i in range(24 * 20)]
    old = make_bars(base, start="2026-11-02", freq="1h")
    new = make_bars([p * 0.9 for p in base], start="2026-11-02", freq="1h")
    contracts = [Contract("BRZ6", date(2026, 11, 20)), Contract("BRF7", date(2026, 12, 18))]
    cont = build_continuous({"BRZ6": old, "BRF7": new}, contracts, days_before=5)
    # весь ряд совпадает с ценами нового контракта, доходности по 0,1% на свечу без скачка
    pd.testing.assert_series_equal(cont["close"], new.loc[cont.index, "close"], check_names=False)
    assert (cont["close"].pct_change().dropna() - 0.001).abs().max() < 1e-9


def test_unknown_adjust_method():
    candles, contracts = _two_contracts()
    with pytest.raises(ValueError):
        build_continuous(candles, contracts, adjust="weird")
