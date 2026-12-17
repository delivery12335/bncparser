import asyncio
import logging
import time

from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter

from .filters import matching
from .messages import AD_FORMAT, message


async def notify(bot, db, uid, market):
    config = await db.settings(uid)
    if not config[-1]:
        return
    rows = await market.sales()
    if rows is None:
        return
    seen = await db.seen(uid, rows.keys())
    ads = [ad for ad in matching(rows, config) if ad.ad_id not in seen]
    for i in range(0, len(ads), 8):
        batch = ads[i : i + 8]
        if await db.settings(uid) != config:
            return
        await bot.send_message(uid, message(batch), **AD_FORMAT)
        await db.mark_sent(uid, batch)


async def autoscan(bot, db, ids, market):
    cooldown = {}
    while True:
        start = time.monotonic()
        try:
            active = await db.subscribers(ids)
        except Exception as exc:
            logging.getLogger(__name__).warning("Subscribers: %s", type(exc).__name__)
            await asyncio.sleep(15)
            continue
        cooldown = {uid: until for uid, until in cooldown.items() if until > start}
        for uid in active:
            if cooldown.get(uid, 0) > start:
                continue
            try:
                await notify(bot, db, uid, market)
            except TelegramForbiddenError:
                await db.set_active(uid, False)
            except TelegramRetryAfter as exc:
                cooldown[uid] = time.monotonic() + exc.retry_after
            except Exception as exc:
                logging.getLogger(__name__).warning("Autoscan: %s", type(exc).__name__)
        await asyncio.sleep(max(1, 15 - (time.monotonic() - start)))
