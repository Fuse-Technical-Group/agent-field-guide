#!/usr/bin/env python3
"""Keeps track of the tools the neighbourhood lends out."""

import argparse
import csv
from pathlib import Path

LOANS = Path(__file__).parent / "loans.csv"


def load(path=LOANS):
    """All loans, oldest first."""
    with open(path, newline="") as f:
        return sorted(csv.DictReader(f), key=lambda loan: loan["date"])


def line(loan):
    return f"{loan['date']}  {loan['item']}  {loan['member']}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="print all loans, oldest first")
    parser.parse_args(argv)

    for loan in load():
        print(line(loan))


if __name__ == "__main__":
    main()
