"""Обработчики Telegram (aiogram 3)."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from aiogram import BaseMiddleware, Bot, F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions, Message, TelegramObject,
)

from ..agent.orchestrator import analyze
from ..agent.report import render

from . import formatting as fmt
from .config import Config
from .market import Market
from .sizing import position_size
from .storage import LIMITS, Storage

log = logging.getLogger(__name__)
# Обработчики регистрируются в списке, а роутер собирается функцией create_router():
# роутер aiogram можно подключить только к одному диспетчеру.
_HANDLERS: list[tuple[str, tuple, Callable]] = []


def _on(kind: str, *filters):
    def deco(fn):
        _HANDLERS.append((kind, filters, fn))
        return fn
    return deco


class _Reg:
    @staticmethod
    def message(*filters):
        return _on("message", *filters)

    @staticmethod
    def callback_query(*filters):
        return _on("callback_query", *filters)


router = _Reg()


def create_router() -> Router:
    r = Router()
    for kind, filters, fn in _HANDLERS:
        getattr(r, kind).register(fn, *filters)
    return r

TIMEFRAMES = ["M15", "H1", "H4", "D1"]

HELP = """<b>Бот анализа фьючерса BR (Brent, Мосбиржа)</b>

📷 Пришлите скриншот из QUIK — бот спросит таймфрейм и пришлёт сводку по данным биржи.
/analyze — сводка без скриншота
/size 90,50 89,90 — сколько контрактов взять при входе 90,50 и стопе 89,90
/settings — депозит, % риска, лимиты
/cancel — отменить ввод

Анализ занимает около минуты: бот читает скрин, считает технику по данным биржи, смотрит открытый интерес на FORTS, ищет новости и сводит всё в итог с размером позиции по вашим настройкам."""


class AccessMiddleware(BaseMiddleware):
    """Пропускает только пользователей из белого списка. Остальных молча игнорирует."""

    def __init__(self, allowed: frozenset[int]):
        self.allowed = allowed

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if user is None or user.id not in self.allowed:
            log.warning(
                "отказ в доступе: user_id=%s name=%s username=%s",
                getattr(user, "id", None), getattr(user, "full_name", None), getattr(user, "username", None),
            )
            return None
        return await handler(event, data)


class SettingsForm(StatesGroup):
    value = State()


class SizeForm(StatesGroup):
    entry = State()
    stop = State()


def parse_number(text: str) -> float:
    cleaned = text.strip().replace(" ", "").replace("\u00a0", "").replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        raise ValueError(f"«{text.strip()}» — не число") from None


def tf_keyboard(request_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=tf, callback_data=f"tf:{request_id}:{tf}") for tf in TIMEFRAMES
    ]])


def settings_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=label, callback_data=f"set:{key}")] for key, (_, _, label) in LIMITS.items()
    ])


def display_name(message: Message | CallbackQuery) -> str | None:
    u = message.from_user
    return u.full_name if u else None


# --- общие команды ------------------------------------------------------------------------

@router.message(CommandStart())
@router.message(Command("help"))
async def cmd_help(message: Message, db: Storage) -> None:
    db.get_user(message.from_user.id, display_name(message))
    await message.answer(HELP)


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Ввод отменён.")


# --- настройки ----------------------------------------------------------------------------

@router.message(Command("settings"))
async def cmd_settings(message: Message, db: Storage) -> None:
    u = db.get_user(message.from_user.id, display_name(message))
    await message.answer(fmt.settings_text(u) + "\n\nЧто изменить?", reply_markup=settings_keyboard())


@router.callback_query(F.data.startswith("set:"))
async def cb_setting(callback: CallbackQuery, state: FSMContext) -> None:
    key = callback.data.split(":", 1)[1]
    if key not in LIMITS:
        await callback.answer("Неизвестная настройка")
        return
    lo, hi, label = LIMITS[key]
    await state.set_state(SettingsForm.value)
    await state.update_data(key=key)
    await callback.message.answer(f"{label}: введите число от {fmt.num(lo, 0 if lo >= 1 else 1)} до {fmt.num(hi, 0 if hi >= 10 else 1)}.\n/cancel — отмена")
    await callback.answer()


@router.message(SettingsForm.value, F.text, ~F.text.startswith("/"))
async def on_setting_value(message: Message, state: FSMContext, db: Storage) -> None:
    key = (await state.get_data())["key"]
    try:
        db.set_setting(message.from_user.id, key, parse_number(message.text))
    except ValueError as exc:
        await message.answer(f"Не принято: {exc}. Попробуйте ещё раз или /cancel.")
        return
    await state.clear()
    await message.answer("Сохранено.\n\n" + fmt.settings_text(db.get_user(message.from_user.id)), reply_markup=settings_keyboard())


# --- скриншот и сводка ----------------------------------------------------------------------

async def _save_screenshot(message: Message, bot: Bot, config: Config) -> str:
    file_id = message.photo[-1].file_id if message.photo else message.document.file_id
    ext = ".jpg" if message.photo else Path(message.document.file_name or "screen.png").suffix or ".png"
    folder = config.screens_dir / str(message.from_user.id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{datetime.now():%Y%m%d_%H%M%S}_{message.message_id}{ext}"
    await bot.download(file_id, destination=path)
    return str(path)


@router.message(F.photo | (F.document.mime_type.startswith("image/")))
async def on_screenshot(message: Message, bot: Bot, db: Storage, config: Config) -> None:
    db.get_user(message.from_user.id, display_name(message))
    path = await _save_screenshot(message, bot, config)
    request_id = db.add_request(message.from_user.id, path)
    await message.answer("Скрин получен. На каком таймфрейме анализируем?", reply_markup=tf_keyboard(request_id))


@router.message(Command("analyze"))
async def cmd_analyze(message: Message, db: Storage) -> None:
    db.get_user(message.from_user.id, display_name(message))
    request_id = db.add_request(message.from_user.id, None)
    await message.answer("На каком таймфрейме анализируем?", reply_markup=tf_keyboard(request_id))


@router.callback_query(F.data.startswith("tf:"))
async def cb_timeframe(callback: CallbackQuery, db: Storage, market: Market, llm=None) -> None:
    _, raw_id, tf = callback.data.split(":")
    req = db.get_request(int(raw_id))
    if req is None or req["user_id"] != callback.from_user.id or tf not in TIMEFRAMES:
        await callback.answer("Запрос не найден")
        return
    await callback.answer()
    msg = callback.message

    if llm is None:  # модель не подключена — только расчёт по данным биржи
        await msg.edit_text(f"Загружаю данные Мосбиржи, {tf}…")
        try:
            snap, spec = await market.analyze_async(tf)
        except Exception as exc:
            log.exception("ошибка сводки запроса %s", raw_id)
            db.finish_request(int(raw_id), tf, None, status="error")
            await msg.edit_text(f"Не удалось получить данные Мосбиржи: {exc}. Попробуйте позже.")
            return
        db.finish_request(int(raw_id), tf, snap)
        await msg.edit_text(fmt.snapshot_text(snap, spec))
        return

    async def progress(text: str) -> None:
        await msg.edit_text(f"⏳ {tf}: {text}")

    user = db.get_user(callback.from_user.id)
    try:
        result = await analyze(llm, market, tf, user, req["screenshot_path"], progress)
    except Exception as exc:
        log.exception("ошибка анализа запроса %s", raw_id)
        db.finish_request(int(raw_id), tf, None, status="error")
        await msg.edit_text(f"Анализ не удался: {type(exc).__name__}. Попробуйте ещё раз через минуту.")
        return
    db.finish_request(int(raw_id), tf, result.journal())
    await msg.edit_text(render(result), link_preview_options=LinkPreviewOptions(is_disabled=True))


# --- калькулятор позиции --------------------------------------------------------------------

async def _reply_size(message: Message, db: Storage, market: Market, entry: float, stop: float) -> None:
    u = db.get_user(message.from_user.id)
    if not u.deposit:
        await message.answer("Сначала задайте депозит: /settings")
        return
    spec = await market.front_spec_async()
    if spec is None:
        await message.answer("Не удалось получить параметры контракта с Мосбиржи. Попробуйте позже.")
        return
    try:
        r = position_size(entry, stop, u.deposit, u.risk_pct, u.max_contracts, u.max_margin_share, spec)
    except ValueError as exc:
        await message.answer(f"Не посчитать: {exc}.")
        return
    await message.answer(fmt.size_text(entry, stop, r, spec, u))


@router.message(Command("size"))
async def cmd_size(message: Message, command: CommandObject, state: FSMContext, db: Storage, market: Market) -> None:
    args = (command.args or "").split()
    if len(args) == 2:
        try:
            entry, stop = parse_number(args[0]), parse_number(args[1])
        except ValueError as exc:
            await message.answer(f"{exc}. Пример: /size 90,50 89,90")
            return
        await _reply_size(message, db, market, entry, stop)
        return
    await state.set_state(SizeForm.entry)
    await message.answer("Цена входа? (/cancel — отмена)")


@router.message(SizeForm.entry, F.text, ~F.text.startswith("/"))
async def on_size_entry(message: Message, state: FSMContext) -> None:
    try:
        await state.update_data(entry=parse_number(message.text))
    except ValueError as exc:
        await message.answer(f"{exc}. Введите цену входа.")
        return
    await state.set_state(SizeForm.stop)
    await message.answer("Цена стопа?")


@router.message(SizeForm.stop, F.text, ~F.text.startswith("/"))
async def on_size_stop(message: Message, state: FSMContext, db: Storage, market: Market) -> None:
    try:
        stop = parse_number(message.text)
    except ValueError as exc:
        await message.answer(f"{exc}. Введите цену стопа.")
        return
    entry = (await state.get_data())["entry"]
    await state.clear()
    await _reply_size(message, db, market, entry, stop)


@router.message()
async def fallback(message: Message) -> None:
    await message.answer("Не понял. Пришлите скриншот из QUIK или наберите /help.")
