"""Пересборка свечей в нужный таймфрейм.

MOEX ISS отдаёт свечи с интервалами 1, 10, 60 минут, день (24) и неделя (7).
M15 собирается из минуток, H4 из часовых. D1 и W1 берутся готовыми из ISS: пересобирать
дневки из внутридневных свечей нельзя, у FORTS торговый день не совпадает с календарным.
"""

from __future__ import annotations

import pandas as pd

# таймфрейм → (интервал ISS, правило pandas для пересборки или None, если брать как есть)
TIMEFRAMES: dict[str, tuple[int, str | None]] = {
    "M1": (1, None),
    "M5": (1, "5min"),
    "M10": (10, None),
    "M15": (1, "15min"),
    "M30": (10, "30min"),
    "H1": (60, None),
    "H4": (60, "4h"),
    "D1": (24, None),
    "W1": (7, None),
}

AGG = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}


def resample(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    """Сборка OHLCV. Пустые интервалы (ночь, клиринг, выходные) выбрасываются."""
    agg = dict(AGG)
    for col in ("contract", "raw_close"):
        if col in df.columns:
            agg[col] = "last"
    out = df.resample(rule, label="left", closed="left").agg(agg)
    return out.dropna(subset=["close"])


def to_timeframe(df: pd.DataFrame, tf: str) -> pd.DataFrame:
    """df — свечи с интервалом TIMEFRAMES[tf][0]."""
    tf = tf.upper()
    if tf not in TIMEFRAMES:
        raise ValueError(f"неизвестный таймфрейм {tf}; доступны: {', '.join(TIMEFRAMES)}")
    rule = TIMEFRAMES[tf][1]
    return df if rule is None else resample(df, rule)
