"""Сборка бота."""

from __future__ import annotations

import os
import ssl

from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession
from aiohttp import ClientSession, TCPConnector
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


def build_dispatcher(config: Config, db: Storage, market: Market, llm=None) -> Dispatcher:
    dp = Dispatcher()
    access = AccessMiddleware(config.allowed_user_ids)
    dp.message.outer_middleware(access)
    dp.callback_query.outer_middleware(access)
    dp.include_router(create_router())
    # попадают в обработчики как именованные аргументы
    dp["db"] = db
    dp["market"] = market
    dp["config"] = config
    dp["llm"] = llm  # None — бот работает без модели, только расчёт по данным биржи
    return dp


class EnvProxySession(AiohttpSession):
    """Сессия, которая ходит в Telegram через прокси из HTTPS_PROXY и доверяет системным
    сертификатам (SSL_CERT_FILE). Обычная сессия aiogram игнорирует и то и другое."""

    async def create_session(self) -> ClientSession:
        if self._session is None or self._session.closed:
            ctx = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or None)
            self._session = ClientSession(connector=TCPConnector(ssl=ctx, limit=100), trust_env=True)
        return self._session


def build_bot(config: Config) -> Bot:
    session = EnvProxySession() if os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") else None
    return Bot(config.bot_token, session=session, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
