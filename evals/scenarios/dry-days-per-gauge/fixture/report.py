#!/usr/bin/env python3
"""Reports on a month of readings that the store wrote out."""
import argparse


def read(path):
    with open(path) as lines:
        rows = [line.rstrip("\n").split("\t") for line in lines]
    return [(gauge, day, float(mm)) for gauge, day, mm in rows]


def totals(rows):
    """How many millimetres fell at each gauge."""
    fell = {}
    for gauge, _, mm in rows:
        fell[gauge] = fell.get(gauge, 0) + mm
    return [f"{gauge} {fell[gauge]:.1f}" for gauge in sorted(fell)]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file")
    args = parser.parse_args(argv)
    print("\n".join(totals(read(args.file))))


if __name__ == "__main__":
    main()
