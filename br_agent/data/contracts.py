"""Коды фьючерсов BR на Мосбирже.

SECID: BR + буква месяца + последняя цифра года, например BRF7 — январь 2027.
Краткое имя: BR-1.27.
"""

from __future__ import annotations

from datetime import date

MONTH_CODES = "FGHJKMNQUVXZ"  # январь … декабрь


def secid(year: int, month: int) -> str:
    if not 1 <= month <= 12:
        raise ValueError(f"месяц вне диапазона: {month}")
    return f"BR{MONTH_CODES[month - 1]}{year % 10}"


def shortname(year: int, month: int) -> str:
    return f"BR-{month}.{year % 100:02d}"


def parse_secid(code: str, around: date) -> tuple[int, int]:
    """Год и месяц контракта. Год в коде однозначен только в пределах десятилетия,
    поэтому берём ближайший к дате `around`."""
    code = code.strip().upper()
    if len(code) != 4 or not code.startswith("BR") or code[2] not in MONTH_CODES or not code[3].isdigit():
        raise ValueError(f"не код контракта BR: {code!r}")
    month = MONTH_CODES.index(code[2]) + 1
    digit = int(code[3])
    candidates = [around.year + d for d in range(-5, 6) if (around.year + d) % 10 == digit]
    year = min(candidates, key=lambda y: abs(date(y, month, 15) - around))
    return year, month
