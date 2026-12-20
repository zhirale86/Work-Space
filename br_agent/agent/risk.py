"""Риск-модуль: детерминированная проверка плана сделки и размер позиции.

Правила (docs/BR_TELEGRAM_AGENT_PLAN.md, 4.5):
- «сделки нет», если консолидатор не предложил сделку, план противоречив, лучшее R:R < 1,5
  или по риску не помещается ни одного контракта;
- базовый % риска — если ничто ниже не сработало;
- половина базового — если субагенты противоречат направлению, уверенность низкая, в ближайшие
  24 часа важное событие или ATR выше обычного в 1,5 раза.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from ..bot.sizing import ContractSpec, SizeResult, position_size
from ..bot.storage import UserSettings
from .events import Event

MIN_RR = 1.5
EVENT_WINDOW_H = 24
HIGH_ATR = 1.5


@dataclass
class TradePlan:
    decision: str                 # long | short | none
    entry_from: float | None = None
    entry_to: float | None = None
    stop: float | None = None
    targets: list[float] = field(default_factory=list)
    confidence: str = "low"       # low | medium | high
    invalidation: str = ""

    @property
    def entry(self) -> float | None:
        if self.entry_from is None:
            return None
        return (self.entry_from + (self.entry_to if self.entry_to is not None else self.entry_from)) / 2

    @classmethod
    def from_llm(cls, d: dict) -> "TradePlan":
        def f(x):
            try:
                return float(str(x).replace(",", ".")) if x is not None else None
            except ValueError:
                return None
        targets = [t for t in (f(x) for x in (d.get("targets") or [])) if t is not None]
        decision = str(d.get("decision", "none")).lower()
        return cls(
            decision=decision if decision in ("long", "short") else "none",
            entry_from=f(d.get("entry_from")),
            entry_to=f(d.get("entry_to")),
            stop=f(d.get("stop")),
            targets=targets[:3],
            confidence=str(d.get("confidence", "low")).lower(),
            invalidation=str(d.get("invalidation") or ""),
        )


@dataclass
class RiskDecision:
    trade: bool
    reasons: list[str]                  # почему сделки нет или почему риск снижен
    risk_pct: float | None = None
    rr: list[float] = field(default_factory=list)
    stop_atr: float | None = None
    size: SizeResult | None = None
    needs_deposit: bool = False


def evaluate(
    plan: TradePlan,
    last_price: float,
    atr: float | None,
    atr_ratio: float | None,
    biases: dict[str, str],             # {"техника": "long", "FORTS": "neutral", ...}
    events: list[Event],
    now: datetime,
    user: UserSettings,
    spec: ContractSpec | None,
) -> RiskDecision:
    if plan.decision == "none":
        return RiskDecision(False, ["консолидатор не видит сделки с приемлемым риском"])

    entry, stop = plan.entry, plan.stop
    if entry is None or stop is None or not plan.targets:
        return RiskDecision(False, ["в плане нет входа, стопа или цели"])
    long = plan.decision == "long"
    if (long and stop >= entry) or (not long and stop <= entry):
        return RiskDecision(False, ["стоп с неправильной стороны от входа — план противоречив"])
    targets = [t for t in plan.targets if (t > entry if long else t < entry)]
    if not targets:
        return RiskDecision(False, ["цели с неправильной стороны от входа — план противоречив"])

    risk_pts = abs(entry - stop)
    rr = [round(abs(t - entry) / risk_pts, 2) for t in targets]
    stop_atr = round(risk_pts / atr, 2) if atr else None
    if max(rr) < MIN_RR:
        return RiskDecision(False, [f"соотношение прибыль/риск {max(rr):.1f} ниже {MIN_RR}"], rr=rr, stop_atr=stop_atr)

    reasons: list[str] = []
    opposite = "short" if long else "long"
    against = [name for name, b in biases.items() if b == opposite]
    if against:
        reasons.append("против направления: " + ", ".join(against))
    if plan.confidence == "low":
        reasons.append("низкая уверенность")
    soon = [e for e in events if 0 <= e.hours_from(now) <= EVENT_WINDOW_H]
    if soon:
        reasons.append("в ближайшие 24 ч: " + ", ".join(f"{e.title} {e.when:%d.%m %H:%M}" for e in soon))
    if atr_ratio and atr_ratio > HIGH_ATR:
        reasons.append(f"волатильность выше обычной ({atr_ratio:.1f}× ATR)")
    risk_pct = user.risk_pct / 2 if reasons else user.risk_pct

    if not user.deposit:
        return RiskDecision(True, reasons, risk_pct, rr, stop_atr, None, needs_deposit=True)
    if spec is None:
        return RiskDecision(True, reasons + ["нет параметров контракта, размер не посчитан"], risk_pct, rr, stop_atr)
    size = position_size(entry, stop, user.deposit, risk_pct, user.max_contracts, user.max_margin_share, spec)
    if size.contracts == 0:
        why = "стоп слишком широкий для допустимого риска" if size.limited_by == "risk" else "не хватает депозита под ГО"
        return RiskDecision(False, reasons + [f"0 контрактов: {why}"], risk_pct, rr, stop_atr, size)
    return RiskDecision(True, reasons, risk_pct, rr, stop_atr, size)
