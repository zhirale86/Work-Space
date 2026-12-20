"""Сборка бота."""

from __future__ import annotations

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand

from .config import Config
from .handlers import AccessMiddleware, create_router
from .market import Market
from .storage import Storage

COMMANDS = [
    BotCommand(command="analyze", description="Сводка по BR без скриншота"),
    BotCommand(command="size", description="Калькулятор позиции: /size вход стоп"),
    BotCommand(command="settings", description="Депозит, % риска, лимиты"),
    BotCommand(command="help", description="Что умеет бот"),
]


def build_dispatcher(config: Config, db: Storage, market: Market) -> Dispatcher:
    dp = Dispatcher()
    access = AccessMiddleware(config.allowed_user_ids)
    dp.message.outer_middleware(access)
    dp.callback_query.outer_middleware(access)
    dp.include_router(create_router())
    # попадают в обработчики как именованные аргументы
    dp["db"] = db
    dp["market"] = market
    dp["config"] = config
    return dp


def build_bot(config: Config) -> Bot:
    return Bot(config.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
