"""Тексты ответов бота (HTML-разметка Telegram)."""

from __future__ import annotations

from datetime import datetime

from ..data.contracts import parse_secid, shortname
from .sizing import ContractSpec, SizeResult
from .storage import LIMITS, UserSettings

STRUCTURE = {"up": "восходящая (выше-выше)", "down": "нисходящая (ниже-ниже)", "range": "боковик", "unknown": "не определена"}


def num(x: float | None, nd: int = 2) -> str:
    if x is None:
        return "—"
    s = f"{x:,.{nd}f}".replace(",", " ").replace(".", ",")
    return s


def pct(x: float | None) -> str:
    if x is None:
        return "—"
    sign = "+" if x > 0 else "−" if x < 0 else ""
    return f"{sign}{num(abs(x))}%"


def contract_label(secid: str, around: datetime) -> str:
    try:
        y, m = parse_secid(secid, around.date())
        return f"{shortname(y, m)} ({secid})"
    except ValueError:
        return secid


def volatility_note(ratio: float | None) -> str:
    if ratio is None:
        return ""
    if ratio < 0.7:
        return " — тихий рынок"
    if ratio > 1.5:
        return " — повышенная волатильность"
    return ""


def snapshot_text(snap: dict, spec: ContractSpec | None) -> str:
    last_bar = datetime.fromisoformat(snap["last_bar"])
    lines = [
        f"<b>{contract_label(snap['contract'] or '?', last_bar)} · {snap['timeframe']}</b>",
        f"Последняя свеча: {last_bar:%d.%m.%Y}" if snap["timeframe"] in ("D1", "W1") else f"Последняя свеча: {last_bar:%d.%m %H:%M} МСК",
        "",
        f"Цена <b>{num(snap['last_price'])}</b> · за 5 свечей {pct(snap['change_pct']['5_bars'])} · за 20 {pct(snap['change_pct']['20_bars'])}",
        f"ATR(14) {num(snap['atr14'], 3)} ({num(snap['atr_vs_median100'])}× от обычного{volatility_note(snap['atr_vs_median100'])})",
    ]
    emas = []
    for n in (20, 50, 200):
        e = snap[f"ema{n}"]
        if e["value"] is None:
            emas.append(f"EMA{n} —")
        else:
            emas.append(f"{'выше' if e['price_above'] else 'ниже'} EMA{n} {num(e['value'])}")
    lines.append("Цена " + ", ".join(emas))
    lines.append(f"Структура: {STRUCTURE.get(snap['structure'], snap['structure'])} · RSI(14) {num(snap['rsi14'], 1)} · объём {num(snap['rel_volume'])}× от среднего")
    lines.append("")
    lines.append("Сопротивления: " + (" · ".join(f"{num(l['price'])} ({l['touches']})" for l in snap["resistances"]) or "нет"))
    lines.append("Поддержки: " + (" · ".join(f"{num(l['price'])} ({l['touches']})" for l in snap["supports"]) or "нет"))
    lines.append("<i>в скобках — число касаний</i>")
    if spec:
        lines.append("")
        lines.append(f"ГО {num(spec.initial_margin, 0)} ₽ · шаг {num(spec.min_step)} = {num(spec.step_price)} ₽")
    lines.append("")
    lines.append("<i>Это расчёт по данным Мосбиржи, не рекомендация. Анализ скрина и выводы появятся на следующем этапе.</i>")
    return "\n".join(lines)


def settings_text(u: UserSettings) -> str:
    return "\n".join([
        "<b>Ваши настройки</b>",
        f"{LIMITS['deposit'][2]}: {num(u.deposit, 0) if u.deposit else 'не задан'}",
        f"{LIMITS['risk_pct'][2]}: {num(u.risk_pct, 1)}",
        f"{LIMITS['max_contracts'][2]}: {u.max_contracts}",
        f"{LIMITS['max_margin_share'][2]}: {num(u.max_margin_share, 0)}",
    ])


LIMITED_BY = {
    "risk": "ограничение по риску",
    "margin": "ограничение по ГО",
    "limit": "ваш лимит контрактов",
}


def size_text(entry: float, stop: float, r: SizeResult, spec: ContractSpec, u: UserSettings) -> str:
    side = "Лонг" if r.direction == "long" else "Шорт"
    head = f"<b>{side} {spec.secid}: вход {num(entry)}, стоп {num(stop)}</b>"
    body = [
        f"Стоп {r.stop_steps} шагов = {num(r.risk_per_contract, 0)} ₽ на контракт",
        f"По риску {num(u.risk_pct, 1)}%: {r.by_risk} · по ГО ({num(u.max_margin_share, 0)}%): {r.by_margin} · лимит: {r.by_limit}",
    ]
    if r.contracts == 0:
        reason = {
            "risk": "стоп слишком широкий для вашего % риска даже на 1 контракт",
            "margin": "ГО одного контракта больше разрешённой доли депозита",
            "limit": "лимит контрактов равен нулю",
        }[r.limited_by]
        body.append(f"\n<b>Сделку не открывать:</b> {reason}.")
    else:
        body.append(
            f"\n<b>{r.contracts} контр.</b> ({LIMITED_BY[r.limited_by]}) · риск {num(r.total_risk, 0)} ₽ "
            f"({num(r.total_risk_pct, 2)}%) · ГО {num(r.margin_total, 0)} ₽"
        )
    body.append("<i>Стоимость шага зависит от курса доллара и меняется каждый клиринг.</i>")
    return "\n".join([head, *body])
