"""Загрузка непрерывного ряда BR нужного таймфрейма из MOEX ISS."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from .continuous import build_continuous, roll_timestamp
from .iss import IssClient
from .resample import TIMEFRAMES, to_timeframe

# сколько календарных дней истории грузить, чтобы получить ~300 свечей таймфрейма
LOOKBACK_DAYS = {"M1": 3, "M5": 7, "M10": 14, "M15": 14, "M30": 30, "H1": 45, "H4": 150, "D1": 450, "W1": 2200}


def load_series(client: IssClient, tf: str, today: date | None = None, days_before_roll: int = 5) -> pd.DataFrame:
    tf = tf.upper()
    interval = TIMEFRAMES[tf][0]
    today = today or date.today()
    start = today - timedelta(days=LOOKBACK_DAYS[tf])

    contracts = client.contracts_between(start, today)
    # нужны контракты, активные хотя бы часть окна: ролл после начала окна
    contracts = [c for c in contracts if roll_timestamp(c, days_before_roll).date() > start]
    candles: dict[str, pd.DataFrame] = {}
    prev_roll: date | None = None
    for c in contracts:
        roll = roll_timestamp(c, days_before_roll).date()
        if prev_roll and prev_roll > today:
            break  # дальние контракты для текущего ряда не нужны
        # грузим с запасом до начала своего окна, чтобы была общая свеча для расчёта разрыва
        frm = max(start, (prev_roll or start) - timedelta(days=7))
        candles[c.secid] = client.candles(c.secid, interval, frm, min(today, c.last_trade_date))
        prev_roll = roll
    used = [c for c in contracts if c.secid in candles]
    series = build_continuous(candles, used, days_before=days_before_roll)
    return to_timeframe(series, tf)
