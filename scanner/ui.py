from aiogram import Dispatcher
from aiogram.filters import Command
from aiogram.types import Message

from .filters import matching, parse_bounds
from .messages import AD_FORMAT, EMPTY, ERROR, HELP, bounds, compact_range, message


def dispatcher(db, ids, market):
    dp = Dispatcher()

    @dp.message(Command("start", "price", "command", "scan", "run", "stop"))
    async def handle(m: Message, command):
        if (
            m.chat.type == "private"
            and (ids is None or m.chat.id in ids)
            and m.from_user is not None
            and not m.from_user.is_bot
            and m.from_user.id == m.chat.id
        ):
            await sales_command(m, db, market, command.command, command.args)

    return dp


async def sales_command(m, db, market, cmd, args):
    uid = m.chat.id
    await db.register(uid)
    if cmd in ("run", "stop"):
        await db.set_active(uid, cmd == "run")
        return await m.answer(
            "Autoscan started. Interval: 15 seconds."
            if cmd == "run"
            else "Autoscan stopped."
        )
    if cmd in ("price", "command") and args:
        try:
            low, high = parse_bounds(args)
        except ValueError:
            return await m.answer(f"Invalid range. Use /{cmd} min max.")
        if high and low > high:
            return await m.answer("Minimum cannot exceed maximum.")
        await db.set_range(uid, low, high, price=cmd == "price")
    config = await db.settings(uid)
    price = bounds(*config[:2])
    limits = "limits " + bounds(*config[2:4])
    first = f"Current price range: {price}."
    second = f"Current limit filter: {limits}."
    if cmd == "start":
        return await m.answer(
            f"Binance P2P USDT/MDL bot is running.\n{first}\n{second}\n{HELP}"
        )
    if cmd != "scan":
        return await m.answer(first if cmd == "price" else second)
    await m.answer(
        f"🔎 Scanning USDT/MDL…\nRate  {compact_range(*config[:2])}  ·  Limits  {compact_range(*config[2:4])}"
    )
    rows = await market.sales()
    if rows is None:
        return await m.answer(ERROR)
    ads = matching(rows, config)
    if not ads:
        return await m.answer(EMPTY)
    for i in range(0, len(ads), 8):
        await m.answer(message(ads[i : i + 8]), **AD_FORMAT)
