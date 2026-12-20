"""Склейка месячных контрактов BR в непрерывный ряд.

Правило ролла: переходим на следующий контракт за `days_before` рабочих дней до последнего
дня торгов текущего. Праздники Мосбиржи не учитываются (берутся будни), для ролла это
сдвигает дату не больше чем на день-два.

Корректировка (back-adjustment): история до ролла приводится к цене нового контракта.
- "ratio" (по умолчанию): умножение на отношение цен нового и старого контракта. Сохраняет
  процентные изменения. Для BR это важно: из-за бэквордации сдвиг в пунктах за год
  набегает до −35 $, и годовая история уезжает в нереальные цены.
- "additive": сдвиг на разницу цен. Сохраняет размах свечей в пунктах.
- "none": без корректировки, на стыках будут разрывы.
Последний сегмент в любом случае совпадает с реальными ценами. Объём не корректируется.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date

import pandas as pd

log = logging.getLogger(__name__)

PRICE_COLS = ["open", "high", "low", "close"]


@dataclass(frozen=True)
class Contract:
    secid: str
    last_trade_date: date


def roll_timestamp(contract: Contract, days_before: int) -> pd.Timestamp:
    """Начало дня, с которого активен следующий контракт."""
    return pd.Timestamp(contract.last_trade_date) - pd.offsets.BDay(days_before)


def build_continuous(
    candles: dict[str, pd.DataFrame],
    contracts: list[Contract],
    days_before: int = 5,
    adjust: str = "ratio",
) -> pd.DataFrame:
    """candles: SECID → свечи с DatetimeIndex и колонками open, high, low, close, volume.

    Возвращает тот же формат плюс колонки `contract` (активный SECID) и `raw_close`
    (цена без корректировки).
    """
    contracts = sorted(contracts, key=lambda c: c.last_trade_date)
    contracts = [c for c in contracts if c.secid in candles and not candles[c.secid].empty]
    if not contracts:
        raise ValueError("нет свечей ни по одному контракту")

    segments: list[pd.DataFrame] = []
    if adjust not in ("ratio", "additive", "none"):
        raise ValueError(f"неизвестный способ корректировки: {adjust}")
    gaps: list[tuple[float, float]] = []  # (цена старого, цена нового) при переходе с сегмента i на i+1
    start: pd.Timestamp | None = None

    for i, contract in enumerate(contracts):
        df = candles[contract.secid].sort_index()
        is_last = i == len(contracts) - 1
        end = None if is_last else roll_timestamp(contract, days_before)

        seg = df
        if start is not None:
            seg = seg[seg.index >= start]
        if end is not None:
            seg = seg[seg.index < end]
        if seg.empty:
            log.warning("контракт %s не дал ни одной свечи в своём окне", contract.secid)
            continue
        seg = seg.copy()
        seg["contract"] = contract.secid
        segments.append(seg)

        if not is_last:
            nxt = candles[contracts[i + 1].secid].sort_index()
            gaps.append(_roll_gap(df, nxt, end, contract.secid, contracts[i + 1].secid))
        start = end

    # gaps относятся к переходам между непустыми сегментами; пустые сегменты отброшены,
    # поэтому выравниваем длину: лишние переходы в конце не нужны.
    gaps = gaps[: len(segments) - 1]

    shift, factor = 0.0, 1.0
    for i in range(len(segments) - 1, -1, -1):
        seg = segments[i]
        seg["raw_close"] = seg["close"]
        if adjust == "ratio":
            seg[PRICE_COLS] = seg[PRICE_COLS] * factor
        elif adjust == "additive":
            seg[PRICE_COLS] = seg[PRICE_COLS] + shift
        if i > 0:
            old_px, new_px = gaps[i - 1]
            shift += new_px - old_px
            factor *= new_px / old_px

    out = pd.concat(segments)
    out = out[~out.index.duplicated(keep="last")].sort_index()
    return out


def _roll_gap(old: pd.DataFrame, new: pd.DataFrame, roll_ts: pd.Timestamp, old_id: str, new_id: str) -> tuple[float, float]:
    """(close старого, close нового) на последней общей свече до ролла."""
    common = old.index[(old.index < roll_ts) & old.index.isin(new.index)]
    if len(common):
        ts = common.max()
        return float(old.at[ts, "close"]), float(new.at[ts, "close"])
    log.warning("нет общих свечей %s/%s до ролла %s, разрыв берётся по соседним свечам", old_id, new_id, roll_ts)
    before = old[old.index < roll_ts]
    after = new[new.index >= roll_ts]
    if before.empty or after.empty:
        return 1.0, 1.0
    return float(before["close"].iloc[-1]), float(after["close"].iloc[0])
