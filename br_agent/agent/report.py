"""Итоговый ответ в формате плана (раздел 5). Тексты от модели экранируются."""

from __future__ import annotations

from datetime import datetime
from html import escape

from ..bot.formatting import contract_label, num
from .orchestrator import Analysis

BIAS = {"long": "↑ вверх", "short": "↓ вниз", "neutral": "→ нейтрально"}
IMPACT = {"up": "↑", "down": "↓", "neutral": "→"}
CONF = {"low": "низкая", "medium": "средняя", "high": "высокая"}
LIMIT = 4000  # предел Telegram — 4096 символов


def _t(text, n: int = 400) -> str:
    s = escape(str(text or "").strip())
    return s if len(s) <= n else s[: n - 1] + "…"


def render(a: Analysis) -> str:
    snap, plan, r = a.snap, a.plan, a.risk
    last_bar = datetime.fromisoformat(snap["last_bar"])
    when = f"{last_bar:%d.%m.%Y}" if a.tf in ("D1", "W1") else f"{last_bar:%d.%m %H:%M} МСК"
    out = [f"<b>{contract_label(snap['contract'], last_bar)} · {a.tf} · данные на {when}</b>", ""]

    if r.trade:
        side = "ЛОНГ" if plan.decision == "long" else "ШОРТ"
        zone = num(plan.entry_from) if plan.entry_to in (None, plan.entry_from) else f"{num(plan.entry_from)}–{num(plan.entry_to)}"
        out.append(f"<b>ИТОГ: {side} от {zone}</b>")
        stop_note = f" ({num(r.stop_atr, 1)} ATR)" if r.stop_atr else ""
        out.append(f"Стоп: {num(plan.stop)}{stop_note}")
        targets = [t for t in plan.targets if (t > plan.entry if plan.decision == "long" else t < plan.entry)]
        out.append("Цели: " + " · ".join(f"{num(t)} (R:R {num(rr, 1)})" for t, rr in zip(targets, r.rr)))
        base = "" if not r.reasons else f" — снижен вдвое: {_t('; '.join(r.reasons), 300)}"
        if r.needs_deposit:
            out.append(f"Риск: {num(r.risk_pct, 2)}% депозита{base}. Задайте депозит в /settings, чтобы посчитать контракты.")
        elif r.size:
            out.append(f"Риск: {num(r.risk_pct, 2)}% депозита{base}")
            out.append(f"→ <b>{r.size.contracts} контр.</b>, риск {num(r.size.total_risk, 0)} ₽, ГО {num(r.size.margin_total, 0)} ₽")
        out.append(f"Отмена сценария: {_t(plan.invalidation, 200)}")
        out.append(f"Уверенность: {CONF.get(plan.confidence, plan.confidence)}")
    else:
        out.append("<b>ИТОГ: СДЕЛКИ НЕТ</b>")
        out.append("Причина: " + _t("; ".join(r.reasons), 400))
        if plan.invalidation:
            out.append("Чего ждать: " + _t(plan.invalidation, 300))
    out.append(_t(a.consolidator.get("reasoning"), 500))
    out.append("")

    tech = a.technical
    out.append(f"<b>Техника</b> {BIAS[tech['bias']]}: {_t(tech.get('summary'), 450)}")
    if a.screen and a.screen.get("levels"):
        out.append(f"Ваши уровни со скрина: {', '.join(num(x) for x in a.screen['levels'])}")
        if tech.get("user_levels_comment"):
            out.append(_t(tech["user_levels_comment"], 250))
    if a.forts:
        out.append(f"<b>FORTS</b> {BIAS[a.forts['bias']]}: {_t(a.forts.get('summary'), 400)}")
    if a.news:
        out.append(f"<b>Новости</b> {BIAS[a.news['bias']]}: {_t(a.news.get('summary'), 300)}")
        for it in a.news.get("items", [])[:4]:
            priced = " (уже в цене)" if it["priced_in"] else ""
            out.append(f"{IMPACT[it['impact']]} {it['date'][5:]} <a href=\"{escape(it['url'], quote=True)}\">{_t(it['title'], 120)}</a>{priced}")
    if a.consolidator.get("contradictions"):
        out.append(f"<b>Противоречия</b>: {_t(a.consolidator['contradictions'], 300)}")
    if a.events:
        out.append("<b>События</b>: " + "; ".join(f"{escape(e.title)} {e.when:%d.%m %H:%M}" for e in a.events[:4]))
    if a.errors:
        out.append(f"<i>Не сработало: {escape(', '.join(a.errors))} — вывод сделан без этих данных.</i>")
    out.append("")
    out.append("⚠️ <i>Это анализ, а не гарантия. Решение и ответственность за сделку на вас.</i>")
    text = "\n".join(out)
    return text if len(text) <= LIMIT else text[: LIMIT - 1] + "…"
