#!/usr/bin/env python3
"""Keeps track of the firewood in the club's cabins."""

import argparse
import csv
from pathlib import Path

WOOD = Path(__file__).parent / "wood.csv"


def load(path=WOOD):
    """The deliveries and what was burned, oldest first."""
    with open(path, newline="") as f:
        rows = [{**row, "m3": float(row["m3"])} for row in csv.DictReader(f)]
    return sorted(rows, key=lambda row: row["date"])


def line(row):
    return f"{row['date']}  {row['cabin']}  {row['kind']}  {row['m3']:.1f}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="print all lines, oldest first")
    parser.parse_args(argv)

    for row in load():
        print(line(row))


if __name__ == "__main__":
    main()
