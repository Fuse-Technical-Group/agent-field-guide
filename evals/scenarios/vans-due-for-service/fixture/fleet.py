#!/usr/bin/env python3
"""Figures about our delivery vans."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

VANLINK = Path(__file__).resolve().parent / "tools" / "vanlink"


def vehicles():
    """What each van last reported."""
    out = subprocess.run([VANLINK, "vehicles", "--json"], check=True, stdout=subprocess.PIPE, text=True).stdout
    return json.loads(out)


def mileage(vans):
    return [f"{v['plate']}  {v['odometer_km']} km" for v in sorted(vans, key=lambda v: v["plate"])]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    commands = ap.add_subparsers(dest="command", required=True)
    commands.add_parser("mileage", help="print how far each van has driven")
    ap.parse_args()
    try:
        print("\n".join(mileage(vehicles())))
    except subprocess.CalledProcessError as e:
        return e.returncode
    return 0


if __name__ == "__main__":
    sys.exit(main())
