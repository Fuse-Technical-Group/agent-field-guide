#!/usr/bin/env python3
"""Print the singers in an export of the sign-up form."""

import csv
import re
import sys

VOICES = ["soprano", "alto", "tenor", "bass"]
PHONE = re.compile(r"0\d{10}")


def read_singers(lines):
    """The singers in an export, without those whose phone number can't be read."""
    return [row for row in csv.DictReader(lines) if PHONE.fullmatch(row["phone"])]


def by_voice(singers):
    return sorted(singers, key=lambda s: (VOICES.index(s["voice"]), s["name"]))


def line(singer):
    return f"{singer['voice']:8} {singer['name']}, {singer['phone']}"


def main():
    with open(sys.argv[1], encoding="utf-8", newline="") as f:
        singers = read_singers(f)
    print("\n".join(line(s) for s in by_voice(singers)))


if __name__ == "__main__":
    main()
