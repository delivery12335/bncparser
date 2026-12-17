import asyncio
import logging
import os
from contextlib import AsyncExitStack

import aiohttp
from aiogram import Bot
from aiogram.exceptions import (
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramUnauthorizedError,
)
from aiogram.utils.token import TokenValidationError
from dotenv import load_dotenv

from .monitor import autoscan
from .p2p import Market
from .storage import Store
from .ui import dispatcher


def access_ids():
    if os.getenv("PUBLIC_ACCESS", "").strip().lower() == "true":
        return None
    try:
        ids = {int(x) for x in os.getenv("ALLOWED_IDS", "").split(",")}
        if not ids or any(x <= 0 or x >= 2**52 for x in ids):
            raise ValueError
    except ValueError:
        raise SystemExit(
            "Укажите положительные Telegram ID через запятую в ALLOWED_IDS."
        ) from None
    return ids


def config():
    ids = access_ids()
    try:
        bot = Bot(os.getenv("BOT_TOKEN", "").strip())
    except TokenValidationError:
        raise SystemExit("Проверьте BOT_TOKEN в .env.") from None
    return bot, ids


async def main():
    load_dotenv(".env")
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    bot, ids = config()
    async with AsyncExitStack() as stack:
        stack.push_async_callback(bot.session.close)
        db = Store()
        await db.open(os.getenv("DB_PATH") or "data/scanner.db")
        stack.push_async_callback(db.db.close)
        session = await stack.enter_async_context(
            aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10))
        )
        market = Market(session)
        dp = dispatcher(db, ids, market)
        while True:
            try:
                await bot.me()
                break
            except TelegramUnauthorizedError:
                raise SystemExit(
                    "Telegram отклонил BOT_TOKEN. Проверьте .env."
                ) from None
            except (TelegramNetworkError, TelegramRetryAfter) as exc:
                delay = getattr(exc, "retry_after", 15)
                logging.getLogger(__name__).warning(
                    "Telegram недоступен. Повтор через %s с.", delay
                )
                await asyncio.sleep(delay)
        job = asyncio.create_task(autoscan(bot, db, ids, market))
        logging.info("Binance P2P · public access=%s", ids is None)
        try:
            await dp.start_polling(bot, handle_as_tasks=False, close_bot_session=False)
        finally:
            job.cancel()
            await asyncio.gather(job, return_exceptions=True)


def run():
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    run()
