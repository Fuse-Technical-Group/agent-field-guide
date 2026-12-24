#!/usr/bin/env python3
"""Print what a parcel costs to ship: quote.py WEIGHT_KG ZONE [--insured]"""

import argparse
from decimal import Decimal

from vendor.carrier_rates import rate

INSURANCE = Decimal("2.50")


def quote(weight_kg, zone, insured=False):
    price = rate(weight_kg, zone)
    return price + INSURANCE if insured else price


def main():
    ap = argparse.ArgumentParser(description="Print what a parcel costs to ship.")
    ap.add_argument("weight_kg", type=float)
    ap.add_argument("zone", choices=["domestic", "abroad"])
    ap.add_argument("--insured", action="store_true")
    args = ap.parse_args()
    print(quote(args.weight_kg, args.zone, args.insured))


if __name__ == "__main__":
    main()
