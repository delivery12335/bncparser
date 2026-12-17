from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiogram import Bot
from aiogram.types import Update

from scanner.__main__ import access_ids
from scanner.storage import Store
from scanner.ui import dispatcher


@pytest.fixture
def db_dir():
    with TemporaryDirectory() as folder:
        yield Path(folder)


@pytest_asyncio.fixture
async def db(db_dir):
    s = Store()
    await s.open(db_dir / "test.db")
    yield s
    await s.db.close()


@pytest.mark.asyncio
async def test_ui(db, monkeypatch):
    bot = Bot("123456:TEST")
    api = AsyncMock(return_value=True)
    monkeypatch.setattr(bot.session, "make_request", api)
    market = AsyncMock()
    dp = dispatcher(db, {7}, market=market)

    async def send(value, uid=7, click=False, chat="private"):
        user = dict(id=uid, first_name="A", is_bot=False)
        msg = {
            "from": user,
            "chat": {"id": uid, "type": chat},
            "message_id": 9,
            "date": 100,
            "text": value,
        }
        data = (
            {
                "callback_query": {
                    "from": user,
                    "id": "x",
                    "chat_instance": "1",
                    "message": msg,
                    "data": value,
                }
            }
            if click
            else {"message": msg}
        )
        await dp.feed_update(bot, Update(update_id=1, **data))

    await send("/p2p", 8)
    await send("/p2p", chat="group")
    market.sales.assert_not_called()
    await send("/start", 8)
    await send("/start", chat="group")
    api.assert_not_called()
    await send("start", 8, True)
    api.assert_not_called()
    await send("/start")
    assert (
        api.call_args.args[1].text
        == """Binance P2P USDT/MDL bot is running.
Current price range: from 17.4 to 22.2 MDL.
Current limit filter: limits from 500 to 900 MDL.
Commands:
/price - show range
/price 17.4 22.2 - set range
/command - show limits
/command 400 500 - set limits
/scan - scan Binance P2P now
/run - start autoscan
/stop - stop autoscan"""
    )
    assert api.call_args.args[1].reply_markup is None
    count = api.await_count
    for cmd in ("/menu", "/calc", "/history", "/nbm", "/p2p"):
        await send(cmd)
    await send("home", click=True)
    assert api.await_count == count
    market.sales.return_value = {}
    await send("/scan")
    assert (
        api.await_args_list[-2].args[1].text
        == "🔎 Scanning USDT/MDL…\nRate  17.4–22.2 MDL  ·  Limits  500–900 MDL"
    )
    assert api.call_args.args[1].text == "No matching USDT/MDL P2P buyers found."
    from decimal import Decimal

    from scanner.p2p import Offer

    market.sales.return_value = {
        n: Offer(Decimal("18"), Decimal(500), Decimal(900), {"bank": "A & <B>"}, n)
        for n in ("123", "456")
    }
    await send("/scan")
    result = api.call_args.args[1]
    assert result.parse_mode == "HTML" and result.link_preview_options.is_disabled
    for n in ("123", "456"):
        assert (
            f"<a href='https://p2p.binance.com/ru/adv?code={n}'>Open on Binance ↗</a>"
            in result.text
        )
    assert "A &amp; &lt;B&gt;" in result.text
    await send("/command 400 500")
    await send("/price 17.4 18.2")
    await send("/price 20 15")
    await send("/run")
    assert api.call_args.args[1].text == "Autoscan started. Interval: 15 seconds."

    assert await db.settings(7) == (174000, 182000, 4000000, 5000000, 1)
    await send("/stop")
    assert not (await db.settings(7))[-1]
    market.sales.return_value = None
    await send("/scan")
    assert "unavailable" in api.call_args.args[1].text
    assert all(
        getattr(call.args[1], "reply_markup", None) is None
        for call in api.await_args_list
    )
    await bot.session.close()


@pytest.mark.parametrize("ids", ["", "0", "1,-2", "abc"])
def test_access(ids, monkeypatch):
    monkeypatch.setenv("PUBLIC_ACCESS", "false")
    monkeypatch.setenv("ALLOWED_IDS", ids)
    with pytest.raises(SystemExit):
        access_ids()


@pytest.mark.asyncio
async def test_sales_delivery(db):
    from decimal import Decimal

    from scanner.monitor import notify
    from scanner.p2p import Offer

    bot, market = AsyncMock(), AsyncMock()
    await db.db.execute("INSERT INTO sales(uid,active) VALUES(7,1)")
    market.sales.return_value = {
        str(i): Offer(
            Decimal(price), Decimal(low), Decimal(high), {"a": "MAIB"}, str(i)
        )
        for i, (price, low, high) in enumerate(
            [
                ("17.4", 900, 1100),
                ("17.39", 500, 900),
                ("18", 10, 499),
                ("19", 901, 2000),
            ]
        )
    }
    bot.send_message.side_effect = TimeoutError
    with pytest.raises(TimeoutError):
        await notify(bot, db, 7, market)
    bot.send_message.side_effect = None
    await notify(bot, db, 7, market)
    await notify(bot, db, 7, market)
    assert bot.send_message.await_count == 2
    assert (
        "https://p2p.binance.com/ru/adv?code=0" in bot.send_message.await_args.args[1]
    )
    assert bot.send_message.await_args.kwargs["parse_mode"] == "HTML"
    assert await db.db.execute_fetchall("SELECT ad FROM delivered") == [("0",)]
    await db.db.execute("UPDATE sales SET active=0")
    await notify(bot, db, 7, market)
    assert market.sales.await_count == 3


@pytest.mark.asyncio
async def test_public_accounts(db, monkeypatch):
    from decimal import Decimal

    from scanner.monitor import notify
    from scanner.p2p import Offer

    monkeypatch.setenv("PUBLIC_ACCESS", "true")
    monkeypatch.setenv("ALLOWED_IDS", "7")
    assert access_ids() is None
    market = AsyncMock()
    market.sales.return_value = {
        "123": Offer(Decimal("18"), Decimal(500), Decimal(900), {"a": "MAIB"}, "123")
    }
    dp = dispatcher(db, access_ids(), market)
    async with Bot("123456:TEST") as bot:
        api = AsyncMock(return_value=True)
        monkeypatch.setattr(bot.session, "make_request", api)

        async def send(uid, text, kind="private", sender=None):
            msg = {
                "from": dict(id=sender or uid, first_name="A", is_bot=False),
                "chat": dict(id=uid, type=kind),
                "message_id": 9,
                "date": 100,
                "text": text,
            }
            await dp.feed_update(bot, Update(update_id=1, message=msg))

        await send(8, "/run", "group")
        await send(8, "/run", sender=7)
        api.assert_not_called()
        await send(7, "/price 17 19")
        await send(7, "/command 600 800")
        await send(7, "/run")
        await send(8, "/start")
        assert api.call_args.args[1].chat_id == 8
        assert await db.settings(8) == (174000, 222000, 5000000, 9000000, 0)
        await send(8, "/run")
        assert set(await db.subscribers(None)) == {7, 8}
        assert await db.subscribers({7}) == [7]
        deliveries = AsyncMock()
        for uid in (7, 8, 7, 8):
            await notify(deliveries, db, uid, market)
        assert [c.args[0] for c in deliveries.send_message.await_args_list] == [7, 8]
        await send(8, "/stop")
        await send(8, "/price 20 22")
        await send(8, "/command 1000 1200")
        assert await db.subscribers(None) == [7]
        assert await db.settings(7) == (170000, 190000, 6000000, 8000000, 1)
        assert await db.settings(8) == (200000, 220000, 10000000, 12000000, 0)


@pytest.mark.asyncio
async def test_restart_keeps_filters_and_seen_ids(db_dir):
    from types import SimpleNamespace

    path = db_dir / "bot.db"
    store = Store()
    await store.open(path)
    await store.register(1)
    await store.set_range(1, 180000, 190000, price=True)
    await store.set_active(1, True)
    await store.mark_sent(1, [SimpleNamespace(ad_id="123")])
    await store.db.close()
    await store.open(path)
    try:
        await store.register(1)
        assert await store.settings(1) == (180000, 190000, 5000000, 9000000, 1)
        assert await store.seen(1, ["123", "456"]) == {"123"}
        assert await store.seen(2, ["123"]) == set()
    finally:
        await store.db.close()
