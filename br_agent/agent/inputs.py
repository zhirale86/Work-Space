"""Сбор чисел для субагентов. Всё синхронное, вызывается в потоке."""

from __future__ import annotations

import logging
from datetime import date, timedelta

import pandas as pd

from ..analysis.snapshot import snapshot
from ..bot.market import Market

log = logging.getLogger(__name__)

HIGHER_TF = {"M15": "H1", "H1": "H4", "H4": "D1", "D1": "W1"}


def technical_inputs(market: Market, tf: str) -> dict:
    out = {"selected": snapshot(market.series(tf), tf)}
    higher = HIGHER_TF.get(tf)
    if higher:
        try:
            out["higher"] = snapshot(market.series(higher), higher)
        except Exception as exc:  # старший ТФ — не критично
            log.warning("нет данных старшего ТФ %s: %s", higher, exc)
    return out


def _pct(a: float, b: float) -> float | None:
    return round((a / b - 1) * 100, 2) if b else None


def forts_inputs(market: Market, contract: str, today: date | None = None) -> dict:
    iss = market.iss()
    today = today or date.today()
    out: dict = {"contract": contract}

    specs = iss.active_contracts()
    # ОИ отдельного контракта искажён роллом (позиции переезжают в следующий), поэтому суммируем
    # по всем контрактам, торговавшимся в окне, включая уже экспирировавшие; цену берём по текущему.
    start = today - timedelta(days=45)
    codes = list(dict.fromkeys([c.secid for c in iss.contracts_between(start, today)] + list(specs["SECID"].head(4))))
    oi_parts = []
    for code in codes:
        h = iss.daily_history(code, today - timedelta(days=45))
        if not h.empty:
            oi_parts.append(h["open_interest"].rename(code))
    price = iss.daily_history(contract, today - timedelta(days=45))["close"] if contract else None
    if oi_parts and price is not None and len(price) >= 2:
        oi = pd.concat(oi_parts, axis=1).fillna(0).sum(axis=1)
        df = pd.concat([price, oi.rename("oi")], axis=1).dropna()
        last = df.iloc[-1]
        rows = {}
        for n in (1, 5, 20):
            if len(df) > n:
                prev = df.iloc[-1 - n]
                rows[f"{n}d"] = {"price_change_pct": _pct(last["close"], prev["close"]),
                                 "oi_change_pct": _pct(last["oi"], prev["oi"])}
        out["open_interest"] = {"date": str(df.index[-1].date()), "contracts_total": int(last["oi"]),
                                "contracts": codes, "changes": rows,
                                "note": "суммарный ОИ всех контрактов BR"}

    if "PREVSETTLEPRICE" in specs.columns and len(specs) >= 2:
        front, nxt = specs.iloc[0], specs.iloc[1]
        out["calendar_spread"] = {
            "front": front["SECID"], "next": nxt["SECID"],
            "front_minus_next": round(float(front["PREVSETTLEPRICE"]) - float(nxt["PREVSETTLEPRICE"]), 2),
            "note": "плюс — бэквордация (ближний дороже), минус — контанго",
        }

    try:
        rate = iss.usd_rub(today - timedelta(days=12))
        if len(rate) >= 2:
            out["usd_rub"] = {"last": round(float(rate.iloc[-1]), 2), "change_pct_10d": _pct(rate.iloc[-1], rate.iloc[0])}
    except Exception as exc:
        log.warning("нет курса USD/RUB: %s", exc)

    try:
        groups = iss.open_interest_groups(today - timedelta(days=22), today - timedelta(days=15))
        if not groups.empty:
            snap = {}
            for g, df in groups.groupby("clgroup"):
                df = df.sort_values("ts")
                snap[g] = {"net": int(df["pos"].iloc[-1]), "net_change_over_period": int(df["pos"].iloc[-1] - df["pos"].iloc[0])}
            out["groups_delayed"] = {"as_of": str(groups["ts"].max().date()), "by_group": snap,
                                     "note": "FIZ — физлица, YUR — юрлица; бесплатные данные с задержкой 14+ дней"}
    except Exception as exc:
        log.warning("нет данных по группам: %s", exc)
    return out
