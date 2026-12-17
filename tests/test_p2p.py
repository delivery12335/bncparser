from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from scanner.p2p import Market, offers


def book(price="20", bank="MAIB", **kwargs):
    ad = dict(
        asset="USDT",
        fiatUnit="MDL",
        tradeType="BUY",
        advNo="1",
        price=price,
        minSingleTransAmount="100",
        maxSingleTransAmount="5000",
        dynamicMaxSingleTransAmount="4000",
        tradableQuantity="100",
        surplusAmount="150",
        tradeMethods=[dict(identifier=bank, tradeMethodName=bank)],
    )
    ad.update(kwargs)
    return offers(dict(code="000000", data=[dict(adv=ad)]))


@pytest.mark.parametrize(
    "changes",
    [
        dict(price="NaN"),
        dict(tradeType="SELL"),
        dict(fiatUnit="EUR"),
        dict(tradableQuantity="0"),
    ],
)
def test_invalid(changes):
    with pytest.raises(ValueError):
        book(**changes)


@pytest.mark.asyncio
async def test_failure_drops_cache():
    market = Market(None)
    market.fetch = AsyncMock(side_effect=[book(), TimeoutError()])
    assert "1" in await market.sales()
    await market.sales()
    market.fetch.assert_awaited_once()
    market.sales_next = 0
    assert await market.sales() is None
    assert market.sales_cache is None


@pytest.mark.asyncio
async def test_backoff():
    session = MagicMock()
    response = session.post.return_value.__aenter__.return_value
    response.status = 429
    response.headers = {"Retry-After": "90"}
    market = Market(session)
    assert await market.sales() is None
    market.sales_next = 0
    await market.sales()
    assert session.post.call_count == 1
    assert session.post.call_args.kwargs["json"]["tradeType"] == "SELL"


@pytest.mark.asyncio
async def test_buyer_prices_highest_first():
    from scanner.filters import matching
    from scanner.messages import message

    market = Market(None)
    market.fetch = AsyncMock(
        return_value=[
            book(price, advNo=str(i), tradeType="BUY")[0]
            for i, price in enumerate(["17.5", "18.1", "17.9"])
        ]
    )
    rows = await market.sales()
    market.fetch.assert_awaited_once_with()
    ads = matching(rows, (174000, 0, 5000000, 9000000, 1))
    assert [ad.ad_id for ad in ads] == ["1", "2", "0"]
    text = message(ads)
    assert text.startswith("<b>Sell USDT → MDL</b>")
    assert text.index("<b>18.10 MDL</b>") < text.index("<b>17.90 MDL</b>")
    assert text.count("Open on Binance ↗") == 3
    assert "Fees unknown" not in text


def test_compact_amounts():
    from scanner.messages import amount

    assert amount(Decimal("2100.00")) == "2 100"
    assert amount(Decimal("17.705"), 2) == "17.705"
    assert amount(Decimal("17.7"), 2) == "17.70"


@pytest.mark.parametrize("bad", ["-1", "nan", "1e2", "1 2 3", "0.00001", ""])
def test_invalid_range(bad):
    from scanner.filters import parse_bounds

    with pytest.raises(ValueError):
        parse_bounds(bad)


def test_capacity_and_decimal_comma():
    from scanner.filters import parse_bounds

    assert parse_bounds("17,4 22.20") == (174000, 222000)
    assert book(tradableQuantity="9.99")[0].maximum == Decimal("199.80")
