"""Индикаторы для технического субагента. Всё считается здесь, LLM получает готовые числа."""

from __future__ import annotations

import pandas as pd


def ema(series: pd.Series, n: int) -> pd.Series:
    return series.ewm(span=n, adjust=False, min_periods=n).mean()


def true_range(df: pd.DataFrame) -> pd.Series:
    prev_close = df["close"].shift(1)
    return pd.concat(
        [df["high"] - df["low"], (df["high"] - prev_close).abs(), (df["low"] - prev_close).abs()], axis=1
    ).max(axis=1)


def atr(df: pd.DataFrame, n: int = 14) -> pd.Series:
    """ATR по Уайлдеру."""
    return true_range(df).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    """RSI по Уайлдеру. Если убытков за период не было, RSI = 100."""
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    out = 100 - 100 / (1 + gain / loss)
    return out.where(loss != 0, 100.0).where(gain.notna())


def relative_volume(volume: pd.Series, n: int = 20) -> pd.Series:
    """Объём свечи к среднему за n предыдущих свечей."""
    return volume / volume.rolling(n).mean().shift(1)


def swings(df: pd.DataFrame, left: int = 3, right: int = 3) -> pd.DataFrame:
    """Локальные экстремумы: максимум (минимум) выше (ниже) `left` свечей слева и `right` справа.

    Последние `right` свечей подтвердить нельзя, они не участвуют.
    Возвращает DataFrame с колонками kind ('high'/'low') и price, индекс — время свечи.
    """
    w = left + right + 1
    hi_max = df["high"].rolling(w, center=False).max().shift(-right)
    lo_min = df["low"].rolling(w, center=False).min().shift(-right)
    is_high = df["high"].eq(hi_max)
    is_low = df["low"].eq(lo_min)
    # из серии равных экстремумов подряд оставляем первый
    is_high &= ~is_high.shift(1, fill_value=False)
    is_low &= ~is_low.shift(1, fill_value=False)
    highs = pd.DataFrame({"kind": "high", "price": df.loc[is_high, "high"]})
    lows = pd.DataFrame({"kind": "low", "price": df.loc[is_low, "low"]})
    return pd.concat([highs, lows]).sort_index()


def levels(sw: pd.DataFrame, tolerance: float) -> pd.DataFrame:
    """Группирует экстремумы в уровни. Ширина уровня (от нижней точки до верхней) не больше
    `tolerance` в пунктах цены, иначе соседние точки сцепляются в широкую полосу.

    Возвращает price (среднее), touches (число касаний), last_touch, сортировка по цене.
    """
    if sw.empty:
        return pd.DataFrame(columns=["price", "touches", "last_touch"])
    pts = sw.reset_index(names="ts").sort_values("price")
    clusters: list[list[tuple[float, pd.Timestamp]]] = []
    for price, ts in zip(pts["price"], pts["ts"]):
        if clusters and price - clusters[-1][0][0] <= tolerance:
            clusters[-1].append((price, ts))
        else:
            clusters.append([(price, ts)])
    return pd.DataFrame(
        {
            "price": [sum(p for p, _ in c) / len(c) for c in clusters],
            "touches": [len(c) for c in clusters],
            "last_touch": [max(t for _, t in c) for c in clusters],
        }
    )


def structure(sw: pd.DataFrame) -> str:
    """По двум последним максимумам и минимумам: 'up' (выше-выше), 'down' (ниже-ниже) или 'range'."""
    highs = sw[sw["kind"] == "high"]["price"]
    lows = sw[sw["kind"] == "low"]["price"]
    if len(highs) < 2 or len(lows) < 2:
        return "unknown"
    hh = highs.iloc[-1] > highs.iloc[-2]
    hl = lows.iloc[-1] > lows.iloc[-2]
    if hh and hl:
        return "up"
    if not hh and not hl:
        return "down"
    return "range"
