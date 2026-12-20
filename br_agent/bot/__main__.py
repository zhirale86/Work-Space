"""Запуск: python -m br_agent.bot"""

import asyncio
import logging

from .app import COMMANDS, build_bot, build_dispatcher
from .config import load_config
from .market import Market
from .storage import Storage
from ..llm.yandex import YandexLLM, YandexSettings


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    config = load_config()
    db = Storage(config.db_path)
    bot = build_bot(config)
    market = Market()
    ya = YandexSettings.from_env()
    llm = YandexLLM(ya) if ya else None
    logging.info("модель: %s", f"Yandex AI Studio ({ya.text_model})" if ya else "не подключена, только данные биржи")
    dp = build_dispatcher(config, db, market, llm)
    # прогрев кэша H1 в фоне: первый запрос пользователя не ждёт загрузку с биржи
    warmup = asyncio.create_task(asyncio.to_thread(lambda: [market.series(tf) for tf in ("H1", "H4")]))
    await bot.set_my_commands(COMMANDS)
    logging.info("бот запущен, пользователей в белом списке: %d", len(config.allowed_user_ids))
    try:
        await dp.start_polling(bot)
    finally:
        warmup.cancel()
        db.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
