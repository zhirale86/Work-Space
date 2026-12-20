import numpy as np
import pandas as pd

from br_agent.analysis import indicators as ind
from br_agent.analysis.snapshot import snapshot
from br_agent.tests.conftest import make_bars


def zigzag(n_waves=6, up=True):
    """Волны по 10 свечей; при up=True каждый следующий максимум и минимум выше."""
    prices, p = [], 100.0
    for w in range(n_waves):
        step = 1.0 if w % 2 == 0 else -0.6
        if not up:
            step = -step
        for _ in range(10):
            p += step
            prices.append(p)
    return prices


def test_ema_of_constant_is_constant():
    s = pd.Series([5.0] * 30)
    assert ind.ema(s, 10).dropna().eq(5.0).all()


def test_atr_constant_range():
    df = make_bars([100.0] * 40, spread=0.5)
    assert abs(ind.atr(df).iloc[-1] - 1.0) < 1e-9


def test_rsi_extremes():
    assert ind.rsi(pd.Series(np.arange(40, dtype=float))).iloc[-1] == 100.0
    assert ind.rsi(pd.Series(np.arange(40, 0, -1, dtype=float))).iloc[-1] == 0.0


def test_relative_volume():
    v = pd.Series([100.0] * 20 + [300.0])
    assert ind.relative_volume(v).iloc[-1] == 3.0


def test_swings_and_structure_up_and_down():
    up = make_bars(zigzag(up=True), spread=0.1)
    sw = ind.swings(up)
    assert (sw["kind"] == "high").sum() >= 2 and (sw["kind"] == "low").sum() >= 2
    assert ind.structure(sw) == "up"
    assert ind.structure(ind.swings(make_bars(zigzag(up=False), spread=0.1))) == "down"


def test_levels_cluster_close_points():
    idx = pd.date_range("2026-12-01", periods=4, freq="1h")
    sw = pd.DataFrame({"kind": ["high", "high", "low", "high"], "price": [93.0, 93.1, 88.7, 93.05]}, index=idx)
    lv = ind.levels(sw, tolerance=0.2)
    assert list(lv["touches"]) == [1, 3]
    assert abs(lv["price"].iloc[1] - 93.05) < 1e-9


def test_levels_do_not_chain_into_wide_band():
    idx = pd.date_range("2026-12-01", periods=6, freq="1h")
    sw = pd.DataFrame({"kind": "high", "price": [90.0, 90.15, 90.3, 90.45, 90.6, 90.75]}, index=idx)
    lv = ind.levels(sw, tolerance=0.2)
    assert (lv["touches"] <= 2).all()
    assert len(lv) == 3


def test_snapshot_shape():
    df = make_bars(zigzag(n_waves=30), spread=0.2)
    df["contract"] = "BRF7"
    snap = snapshot(df, "H1")
    assert snap["contract"] == "BRF7"
    assert snap["structure"] == "up"
    assert snap["ema200"]["value"] is not None
    assert all(s["price"] < snap["last_price"] for s in snap["supports"])
    assert all(r["price"] > snap["last_price"] for r in snap["resistances"])
