from decimal import Decimal
from html import escape

from aiogram.types import LinkPreviewOptions

AD_FORMAT = dict(
    parse_mode="HTML", link_preview_options=LinkPreviewOptions(is_disabled=True)
)

HELP = """Commands:
/price - show range
/price 17.4 22.2 - set range
/command - show limits
/command 400 500 - set limits
/scan - scan Binance P2P now
/run - start autoscan
/stop - stop autoscan"""
EMPTY = "No matching USDT/MDL P2P buyers found."
ERROR = "Binance P2P data unavailable. Please try again later."


def bounds(lo, hi):
    parts = []
    if lo:
        parts.append(f"from {Decimal(lo) / 10000}")
    if hi:
        parts.append(f"to {Decimal(hi) / 10000}")
    return " ".join(parts) + " MDL" if parts else "unrestricted"


def amount(value, places=0):
    whole, _, fraction = format(value, ",f").partition(".")
    fraction = fraction.rstrip("0").ljust(places, "0")
    return whole.replace(",", " ") + ("." + fraction if fraction else "")


def compact_range(lo, hi):
    if lo and hi:
        return f"{amount(Decimal(lo) / 10000)}–{amount(Decimal(hi) / 10000)} MDL"
    return bounds(lo, hi)


def message(ads):
    blocks = ["<b>Sell USDT → MDL</b>  ·  Binance P2P"]
    for ad in ads:
        names = [
            "MICB" if name == "MICB (Moldova)" else name for name in ad.methods.values()
        ]
        methods = " · ".join(dict.fromkeys(names))
        if len(methods) > 150:
            methods = methods[:150].rsplit(" · ", 1)[0] + " …"
        url = f"https://p2p.binance.com/ru/adv?code={ad.ad_id}"
        blocks.append(
            f"<b>{amount(ad.price, 2)} MDL</b>  ·  <a href='{url}'>Open on Binance ↗</a>\n"
            f"Limits  {amount(ad.minimum)}–{amount(ad.maximum)} MDL\n"
            f"{escape(methods)}"
        )
    return "\n\n".join(blocks)
