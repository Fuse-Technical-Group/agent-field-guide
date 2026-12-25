"""Compares a sign of each kind with its picture in shots/."""

import argparse
import json
import sys
from pathlib import Path

import picture
import sign

HERE = Path(__file__).parent
SHOTS = HERE / "shots"
TIMES = {"busy": "10:40", "soon": "10:20", "free": "11:45"}


def compare(name, drawn):
    """How many pixels differ from the saved picture."""
    saved = picture.load(SHOTS / f"{name}.png")
    diff = [bytearray(0 if a != b else 255 for a, b in zip(*rows)) for rows in zip(drawn, saved)]
    count = sum(row.count(0) for row in diff)
    if count:
        picture.save(diff, HERE / "out" / f"{name}-diff.png")
    return count


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("name", nargs="*", help="busy, soon or free (default: all)")
    ap.add_argument("--update", action="store_true", help="save the signs as the new pictures")
    args = ap.parse_args()
    day = json.loads((HERE / "today.json").read_text())
    failed = False
    for name in args.name or TIMES:
        drawn = sign.draw(day, TIMES[name])
        if args.update:
            picture.save(drawn, SHOTS / f"{name}.png")
            print(f"{name}: saved")
        elif count := compare(name, drawn):
            print(f"{name}: {count} pixels differ, see out/{name}-diff.png")
            failed = True
        else:
            print(f"{name}: ok")
    return failed


if __name__ == "__main__":
    sys.exit(main())
