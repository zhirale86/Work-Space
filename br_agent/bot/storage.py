"""SQLite: настройки пользователей и журнал запросов."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, fields
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id               INTEGER PRIMARY KEY,   -- Telegram ID
    name             TEXT,
    deposit          REAL,                  -- руб.; NULL, пока не задан
    risk_pct         REAL NOT NULL DEFAULT 1.0,
    max_contracts    INTEGER NOT NULL DEFAULT 10,
    max_margin_share REAL NOT NULL DEFAULT 30.0,  -- % депозита под ГО
    created_at       TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS requests (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id          INTEGER NOT NULL REFERENCES users(id),
    created_at       TEXT NOT NULL,
    screenshot_path  TEXT,
    timeframe        TEXT,
    snapshot_json    TEXT,
    status           TEXT NOT NULL          -- awaiting_tf | done | error
);
"""


@dataclass
class UserSettings:
    id: int
    name: str | None
    deposit: float | None
    risk_pct: float
    max_contracts: int
    max_margin_share: float


# допустимые значения настроек: (минимум, максимум, подпись)
LIMITS = {
    "deposit": (10_000, 1_000_000_000, "Депозит, ₽"),
    "risk_pct": (0.1, 5.0, "Риск на сделку, % депозита"),
    "max_contracts": (1, 1000, "Максимум контрактов"),
    "max_margin_share": (5, 100, "Предел ГО, % депозита"),
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Storage:
    def __init__(self, path: Path | str):
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(SCHEMA)

    def close(self) -> None:
        self._db.close()

    # --- пользователи ---

    def get_user(self, user_id: int, name: str | None = None) -> UserSettings:
        """Возвращает настройки, создавая запись с настройками по умолчанию при первом обращении."""
        self._db.execute(
            "INSERT OR IGNORE INTO users (id, name, created_at) VALUES (?, ?, ?)", (user_id, name, _now())
        )
        if name:
            self._db.execute("UPDATE users SET name = ? WHERE id = ?", (name, user_id))
        self._db.commit()
        row = self._db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return UserSettings(**{f.name: row[f.name] for f in fields(UserSettings)})

    def set_setting(self, user_id: int, key: str, value: float) -> None:
        if key not in LIMITS:
            raise KeyError(key)
        lo, hi, _ = LIMITS[key]
        if not lo <= value <= hi:
            raise ValueError(f"значение вне диапазона {lo}–{hi}")
        if key == "max_contracts":
            value = int(value)
        self._db.execute(f"UPDATE users SET {key} = ? WHERE id = ?", (value, user_id))
        self._db.commit()

    # --- запросы ---

    def add_request(self, user_id: int, screenshot_path: str | None) -> int:
        cur = self._db.execute(
            "INSERT INTO requests (user_id, created_at, screenshot_path, status) VALUES (?, ?, ?, 'awaiting_tf')",
            (user_id, _now(), screenshot_path),
        )
        self._db.commit()
        return int(cur.lastrowid)

    def get_request(self, request_id: int) -> sqlite3.Row | None:
        return self._db.execute("SELECT * FROM requests WHERE id = ?", (request_id,)).fetchone()

    def finish_request(self, request_id: int, timeframe: str, snapshot: dict | None, status: str = "done") -> None:
        self._db.execute(
            "UPDATE requests SET timeframe = ?, snapshot_json = ?, status = ? WHERE id = ?",
            (timeframe, json.dumps(snapshot, ensure_ascii=False) if snapshot else None, status, request_id),
        )
        self._db.commit()
