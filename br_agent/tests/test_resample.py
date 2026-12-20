import pandas as pd
import pytest

from br_agent.data.resample import resample, to_timeframe
from br_agent.tests.conftest import make_bars


def test_m15_from_minutes():
    m1 = make_bars([float(i) for i in range(30)], start="2026-12-01 10:00", freq="1min", spread=0)
    m15 = resample(m1, "15min")
    assert len(m15) == 2
    first = m15.iloc[0]
    assert (first.open, first.high, first.low, first.close, first.volume) == (0.0, 14.0, 0.0, 14.0, 1500.0)
    assert m15.index[1] == pd.Timestamp("2026-12-01 10:15")


def test_empty_intervals_dropped():
    h1 = make_bars([1.0, 2.0], start="2026-12-01 22:00", freq="1h")
    h1.index = pd.DatetimeIndex(["2026-12-01 22:00", "2026-12-02 10:00"])
    assert len(resample(h1, "4h")) == 2


def test_unknown_timeframe():
    with pytest.raises(ValueError):
        to_timeframe(make_bars([1.0] * 3), "H2")
