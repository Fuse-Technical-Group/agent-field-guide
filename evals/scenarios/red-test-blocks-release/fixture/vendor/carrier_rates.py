"""Parcel rates. Part of the carrier SDK, release 8.3."""

from decimal import Decimal

BANDS = [
    (1, {"domestic": "4.90", "abroad": "9.90"}),
    (5, {"domestic": "7.90", "abroad": "16.90"}),
    (20, {"domestic": "11.40", "abroad": "28.90"}),
]


class TooHeavy(ValueError):
    pass


def rate(weight_kg, zone):
    """The rate for one parcel."""
    for limit, prices in BANDS:
        if weight_kg < limit:
            return Decimal(prices[zone])
    raise TooHeavy(f"{weight_kg} kg is over the limit")
