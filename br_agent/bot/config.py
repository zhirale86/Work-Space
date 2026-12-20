"""Настройки бота из переменных окружения (или файла .env рядом с запуском)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    bot_token: str
    allowed_user_ids: frozenset[int]
    data_dir: Path

    @property
    def db_path(self) -> Path:
        return self.data_dir / "bot.sqlite3"

    @property
    def screens_dir(self) -> Path:
        return self.data_dir / "screens"


def parse_ids(raw: str) -> frozenset[int]:
    """'111, 222 333' → {111, 222, 333}. Пустые и нечисловые куски — ошибка, чтобы опечатка не открыла доступ."""
    ids = set()
    for part in raw.replace(",", " ").split():
        if not part.lstrip("-").isdigit():
            raise ValueError(f"ALLOWED_USER_IDS: «{part}» — не числовой Telegram ID")
        ids.add(int(part))
    return frozenset(ids)


def load_env_file(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():  # utf-8-sig: Блокнот может добавить BOM
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip('"'))


def load_config() -> Config:
    load_env_file(Path(".env"))
    token = os.environ.get("BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("Не задан BOT_TOKEN (токен от @BotFather).")
    ids = parse_ids(os.environ.get("ALLOWED_USER_IDS", ""))
    if not ids:
        raise SystemExit("Не задан ALLOWED_USER_IDS: без белого списка бот не запускается.")
    data_dir = Path(os.environ.get("DATA_DIR", "data"))
    data_dir.mkdir(parents=True, exist_ok=True)
    return Config(token, ids, data_dir)
