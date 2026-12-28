#!/usr/bin/env python3
"""Lists what the village press has pressed."""

import argparse
import csv
from pathlib import Path

PRESSINGS = Path(__file__).parent / "pressings.csv"


def load(path=PRESSINGS):
    """The pressings in the file, oldest first."""
    with open(path, newline="") as f:
        rows = [
            {"date": row["date"], "name": row["name"], "kg": float(row["kg"]), "litres": float(row["litres"])}
            for row in csv.DictReader(f)
        ]
    return sorted(rows, key=lambda row: row["date"])


def line(row):
    return f"{row['date']}  {row['name']}  {row['kg']:.1f} kg  {row['litres']:.1f} l"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="print all pressings, oldest first")
    parser.parse_args()
    for row in load():
        print(line(row))


if __name__ == "__main__":
    main()
