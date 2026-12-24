"""List the firings of the kiln."""

import argparse
import csv
import json


def read(path):
    with open(path, newline="") as f:
        return [{"day": row["day"], "load": row["load"], "peak": int(row["peak_f"]), "held": int(row["held"])}
                for row in csv.DictReader(f)]


def table(firings):
    from tabulate import tabulate

    rows = [(f["day"], f["load"], f"{f['peak']} °F", f"{f['held']} min") for f in firings]
    return tabulate(rows, headers=("Day", "Load", "Peak", "Held"), tablefmt="simple")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true", help="print a JSON list instead of a table")
    args = ap.parse_args(argv)
    firings = read("firings.csv")
    print(json.dumps(firings) if args.json else table(firings))


if __name__ == "__main__":
    main()
