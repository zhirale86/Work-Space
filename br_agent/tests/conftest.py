import numpy as np
import pandas as pd
import pytest


def make_bars(closes, start="2026-11-02 10:00", freq="1h", spread=0.5, volume=100):
    idx = pd.date_range(start, periods=len(closes), freq=freq)
    c = pd.Series(closes, index=idx, dtype=float)
    o = c.shift(1).fillna(c.iloc[0])
    return pd.DataFrame({
        "open": o,
        "high": np.maximum(o, c) + spread,
        "low": np.minimum(o, c) - spread,
        "close": c,
        "volume": float(volume),
    })


@pytest.fixture
def bars():
    return make_bars
