"""Show the kiln's firings."""

import argparse
import csv
from datetime import datetime
from pathlib import Path

FIRINGS = Path("firings.csv")


def load(path=FIRINGS):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def line(firing):
    started, ended = (datetime.fromisoformat(firing[key]) for key in ("started", "ended"))
    hours, rest = divmod(int((ended - started).total_seconds()), 3600)
    return f"{started:%Y-%m-%d}  {firing['kind']:<6}  {firing['peak_c']:>4} °C  {hours} h {rest // 60:02} min"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    commands = ap.add_subparsers(dest="action", required=True)
    show = commands.add_parser("show", help="print the firings")
    show.add_argument("--kind", choices=["bisque", "glaze"], help="print only this kind")
    args = ap.parse_args()
    for firing in load():
        if args.kind in (None, firing["kind"]):
            print(line(firing))


if __name__ == "__main__":
    main()
