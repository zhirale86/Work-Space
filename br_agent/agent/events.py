"""Плановые события, которые двигают нефть. Время публикаций — по расписанию в Нью-Йорке,
переводится в МСК с учётом летнего времени США. Праздники США не учитываются."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
MSK = ZoneInfo("Europe/Moscow")

# (день недели: 0 = понедельник, время в Нью-Йорке, название)
WEEKLY = [
    (1, time(16, 30), "Запасы нефти API (США)"),
    (2, time(10, 30), "Запасы нефти EIA (США)"),
    (4, time(13, 0), "Буровые установки Baker Hughes"),
]


@dataclass(frozen=True)
class Event:
    when: datetime  # МСК
    title: str

    def hours_from(self, now: datetime) -> float:
        return (self.when - now).total_seconds() / 3600


def upcoming(now: datetime, horizon_hours: float = 48, expiry: date | None = None, contract: str | None = None) -> list[Event]:
    """События в окне [now, now + horizon]. now — с часовым поясом или МСК без пояса."""
    if now.tzinfo is None:
        now = now.replace(tzinfo=MSK)
    end = now + timedelta(hours=horizon_hours)
    out: list[Event] = []
    ny_today = now.astimezone(NY).date()
    for d in range(-1, int(horizon_hours // 24) + 3):
        day = ny_today + timedelta(days=d)
        for weekday, t, title in WEEKLY:
            if day.weekday() == weekday:
                when = datetime.combine(day, t, NY).astimezone(MSK)
                if now <= when <= end:
                    out.append(Event(when, title))
    if expiry:
        when = datetime.combine(expiry, time(18, 50), MSK)  # окончание основной сессии в день экспирации
        if now <= when <= end + timedelta(days=3):
            out.append(Event(when, f"Экспирация {contract or 'контракта'}"))
    return sorted(out, key=lambda e: e.when)
