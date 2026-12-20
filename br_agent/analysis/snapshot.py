"""Сводка чисел по графику для технического субагента."""

from __future__ import annotations

import pandas as pd

from . import indicators as ind


def _r(x, nd: int = 2):
    return None if x is None or pd.isna(x) else round(float(x), nd)


def snapshot(df: pd.DataFrame, tf: str, n_levels: int = 3) -> dict:
    """df — свечи одного таймфрейма (желательно 250+ штук, иначе EMA200 будет None)."""
    if len(df) < 20:
        raise ValueError(f"мало свечей для анализа: {len(df)}")
    close = df["close"]
    last = float(close.iloc[-1])
    atr_s = ind.atr(df)
    atr_now = atr_s.iloc[-1]
    atr_median = atr_s.tail(100).median()

    emas = {n: ind.ema(close, n) for n in (20, 50, 200)}
    ema_info = {}
    for n, s in emas.items():
        v = s.iloc[-1]
        slope = s.iloc[-1] - s.iloc[-6] if len(s.dropna()) > 5 else None
        ema_info[f"ema{n}"] = {
            "value": _r(v),
            "price_above": None if pd.isna(v) else bool(last > v),
            "slope_5bars": _r(slope, 3),
        }

    sw = ind.swings(df)
    # допуск по медианному ATR: в тихие часы (выходные сессии) текущий ATR мал и дробит уровни
    tol = float(atr_median) * 0.5 if pd.notna(atr_median) else last * 0.002
    lv = ind.levels(sw, tolerance=tol)
    supports = lv[lv["price"] < last].sort_values("price", ascending=False).head(n_levels)
    resistances = lv[lv["price"] > last].sort_values("price").head(n_levels)

    def level_rows(frame: pd.DataFrame) -> list[dict]:
        return [
            {"price": _r(r.price), "touches": int(r.touches), "distance_atr": _r(abs(r.price - last) / atr_now, 2)}
            for r in frame.itertuples()
        ]

    def change(n: int):
        return _r((last / close.iloc[-1 - n] - 1) * 100) if len(close) > n else None

    return {
        "timeframe": tf,
        "last_bar": df.index[-1].isoformat(),
        "contract": df["contract"].iloc[-1] if "contract" in df.columns else None,
        "last_price": _r(last),
        "change_pct": {"5_bars": change(5), "20_bars": change(20)},
        **ema_info,
        "atr14": _r(atr_now, 3),
        "atr_vs_median100": _r(atr_now / atr_median) if atr_median else None,
        "rsi14": _r(ind.rsi(close).iloc[-1], 1),
        "rel_volume": _r(ind.relative_volume(df["volume"]).iloc[-1]),
        "structure": ind.structure(sw),
        "supports": level_rows(supports),
        "resistances": level_rows(resistances),
    }
