"""Show who signed up to bring what to the repair café."""

import argparse
import csv
from pathlib import Path

SIGNUPS = Path(__file__).with_name("signups.csv")


def load(path=SIGNUPS):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def list_lines(signups):
    return [f"{s['date']}  {s['ticket']}  {s['item']} ({s['kind']}): {s['fault']}" for s in signups]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    commands = ap.add_subparsers(dest="action", required=True)
    commands.add_parser("list", help="print every sign-up")
    ap.parse_args()
    print("\n".join(list_lines(load())))


if __name__ == "__main__":
    main()
