"""The allotment's watering rota."""

import argparse
import csv
from pathlib import Path

ROTA = Path(__file__).with_name("rota.csv")


def load(path=ROTA):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def show(rota):
    return "\n".join(f"{day['date']}  plot {day['plot']}" for day in rota)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    commands = ap.add_subparsers(dest="action", required=True)
    commands.add_parser("show", help="print the rota")
    ap.parse_args()
    print(show(load()))


if __name__ == "__main__":
    main()
