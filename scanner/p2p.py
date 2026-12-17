import asyncio
import re
import time
from dataclasses import dataclass
from decimal import ROUND_FLOOR, Decimal

import aiohttp

URL = "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"
STEP = Decimal("0.01")
CACHE_SECONDS = 15


@dataclass
class Offer:
    price: Decimal
    minimum: Decimal
    maximum: Decimal
    methods: dict[str, str]
    ad_id: str


def number(value):
    if not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,10})?", str(value)):
        raise ValueError
    return Decimal(str(value))


def offers(payload: dict) -> list[Offer]:
    rows = payload.get("data")
    if payload.get("code") != "000000" or not isinstance(rows, list):
        raise ValueError
    result = []
    for row in rows:
        try:
            ad = row["adv"]
            if (ad["asset"], ad["fiatUnit"], ad["tradeType"]) != (
                "USDT",
                "MDL",
                "BUY",
            ):
                continue
            price = number(ad["price"])
            low = number(ad["minSingleTransAmount"])
            high = min(
                number(ad["maxSingleTransAmount"]),
                number(ad["dynamicMaxSingleTransAmount"]),
                price * number(ad["tradableQuantity"]),
                price * number(ad["surplusAmount"]),
            ).quantize(STEP, ROUND_FLOOR)
            methods = {
                m["identifier"]: " ".join(m["tradeMethodName"].split())[:45]
                for m in ad["tradeMethods"]
                if isinstance(m.get("identifier"), str)
                and m["identifier"].strip()
                and m["tradeMethodName"].strip()
            }
            if price and 0 < low <= high and methods:
                result.append(
                    Offer(price, low, high, methods, str(ad.get("advNo", "")))
                )
        except (KeyError, TypeError, AttributeError, ValueError, ArithmeticError):
            continue
    if rows and not result:
        raise ValueError
    return result


class Market:
    def __init__(self, session: aiohttp.ClientSession):
        self.session = session
        self.blocked = 0
        self.sales_lock = asyncio.Lock()
        self.sales_cache = None
        self.sales_next = 0

    async def fetch(self) -> list[Offer]:
        body = dict(
            asset="USDT", fiat="MDL", tradeType="SELL", page=1, rows=20, payTypes=[]
        )
        async with self.session.post(URL, json=body, allow_redirects=False) as response:
            if response.status in (418, 429):
                delay = response.headers.get("Retry-After", "")
                self.blocked = max(
                    self.blocked,
                    time.monotonic()
                    + max(
                        60, int(delay) if re.fullmatch("[0-9]{1,9}", delay) else 3600
                    ),
                )
            if response.status != 200:
                raise ValueError
            return offers(await response.json())

    async def sales(self) -> dict[str, Offer] | None:
        async with self.sales_lock:
            now = time.monotonic()
            if now < self.blocked:
                return None
            if now >= self.sales_next:
                self.sales_next = now + CACHE_SECONDS
                self.sales_cache = None
                try:
                    # The user sells USDT to advertisers posting BUY orders.
                    rows = await self.fetch()
                    self.sales_cache = {
                        a.ad_id: a
                        for a in rows
                        if re.fullmatch(r"[0-9]{1,40}", a.ad_id)
                    }
                    if rows and not self.sales_cache:
                        self.sales_cache = None
                except (aiohttp.ClientError, TimeoutError, ValueError, AttributeError):
                    pass
            return self.sales_cache
