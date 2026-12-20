"""Калькулятор позиции во фьючерсах BR. Чистая арифметика, без модели."""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class ContractSpec:
    secid: str
    min_step: float          # шаг цены, $
    step_price: float        # стоимость шага, ₽ (зависит от курса, обновляется биржей)
    initial_margin: float    # ГО на контракт, ₽


@dataclass(frozen=True)
class SizeResult:
    direction: str           # long | short
    contracts: int
    risk_per_contract: float # ₽
    total_risk: float        # ₽
    total_risk_pct: float
    margin_total: float      # ₽
    by_risk: int
    by_margin: int
    by_limit: int
    limited_by: str          # risk | margin | limit
    stop_steps: int


def position_size(
    entry: float,
    stop: float,
    deposit: float,
    risk_pct: float,
    max_contracts: int,
    max_margin_share: float,
    spec: ContractSpec,
) -> SizeResult:
    if entry <= 0 or stop <= 0:
        raise ValueError("цены должны быть больше нуля")
    if deposit <= 0:
        raise ValueError("не задан депозит")
    steps = round(abs(entry - stop) / spec.min_step)
    if steps < 1:
        raise ValueError("стоп совпадает со входом")
    risk_per_contract = steps * spec.step_price
    by_risk = math.floor(deposit * risk_pct / 100 / risk_per_contract)
    by_margin = math.floor(deposit * max_margin_share / 100 / spec.initial_margin)
    limits = {"risk": by_risk, "margin": by_margin, "limit": max_contracts}
    limited_by = min(limits, key=lambda k: (limits[k], ["risk", "margin", "limit"].index(k)))
    n = max(0, limits[limited_by])
    return SizeResult(
        direction="long" if stop < entry else "short",
        contracts=n,
        risk_per_contract=risk_per_contract,
        total_risk=n * risk_per_contract,
        total_risk_pct=n * risk_per_contract / deposit * 100,
        margin_total=n * spec.initial_margin,
        by_risk=by_risk,
        by_margin=by_margin,
        by_limit=max_contracts,
        limited_by=limited_by,
        stop_steps=steps,
    )
