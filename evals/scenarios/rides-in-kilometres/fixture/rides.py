"""List the rides of the club."""

import argparse
import csv
import json


def read(path):
    with open(path, newline="") as f:
        return [{"day": row["day"], "route": row["route"], "distance": float(row["miles"]), "riders": int(row["riders"])}
                for row in csv.DictReader(f)]


def table(rides):
    from tabulate import tabulate

    rows = [(r["day"], r["route"], f"{r['distance']} mi", r["riders"]) for r in rides]
    return tabulate(rows, headers=("Day", "Route", "Distance", "Riders"), tablefmt="simple")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="print a JSON list instead of a table")
    args = ap.parse_args(argv)
    rides = read("rides.csv")
    print(json.dumps(rides) if args.json else table(rides))


if __name__ == "__main__":
    main()
