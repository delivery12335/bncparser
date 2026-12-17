"""Filter by price and overlap with the user's payment range.

The database stores MDL in units of 0.0001. Zero means an open bound.
"""

import re
from decimal import Decimal

SCALE = 10_000


def parse_bounds(raw: str) -> tuple[int, int]:
    parts = raw.replace(",", ".").split()
    if len(parts) not in (1, 2) or not all(
        re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,4})?", x) for x in parts
    ):
        raise ValueError("Invalid range")
    low, high = [int(Decimal(x) * SCALE) for x in (parts + ["0"])[:2]]
    return low, high


def matching(rows, config):
    lo, hi, minimum, maximum, _ = config
    return [
        ad
        for ad in sorted(rows.values(), key=lambda offer: offer.price, reverse=True)
        if lo <= ad.price * SCALE
        and (not hi or ad.price * SCALE <= hi)
        and ad.maximum * SCALE >= minimum
        and (not maximum or ad.minimum * SCALE <= maximum)
    ]
