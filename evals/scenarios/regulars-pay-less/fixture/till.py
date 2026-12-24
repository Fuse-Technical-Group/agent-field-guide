"""The till: sells passes and rentals, and keeps the list of visits."""

import argparse
import csv
import tomllib
from datetime import date
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).parent
PRICES = HERE / "prices.toml"
MEMBERS = HERE / "data" / "members.csv"
VISITS = HERE / "data" / "visits.csv"


def prices():
    items = tomllib.loads(PRICES.read_text())["items"]
    return {name: Decimal(price) for name, price in items.items()}


def members():
    with MEMBERS.open(newline="") as f:
        return {row["member"]: row for row in csv.DictReader(f)}


def price_of(item, member=None):
    """What `item` costs, in euros. `member` is a row of members.csv, or None for a guest."""
    return prices()[item]


def add_visit(member, day):
    with VISITS.open("a", newline="") as f:
        csv.writer(f, lineterminator="\n").writerow([day.isoformat(), member["member"]])


def receipt(item, price, member=None):
    lines = [f"{item:<12}{price:>8} EUR"]
    if member:
        lines.append(f"Member {member['member']} since {member['since']}")
    return "\n".join(lines)


def sell(item, number=None, day=None):
    member = members()[number] if number else None
    if member and item == "day-pass":
        add_visit(member, day or date.today())
    return receipt(item, price_of(item, member), member)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    commands = ap.add_subparsers(dest="command", required=True)
    selling = commands.add_parser("sell", help="sell one item")
    selling.add_argument("item", choices=sorted(prices()))
    selling.add_argument("member", nargs="?", choices=sorted(members()), metavar="MEMBER")
    args = ap.parse_args()
    print(sell(args.item, args.member))


if __name__ == "__main__":
    main()
