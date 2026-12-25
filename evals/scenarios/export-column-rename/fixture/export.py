"""Print the logged crossings as CSV, oldest first."""

import csv
import json
import sys
from pathlib import Path

LOG = Path(__file__).parent / "data" / "crossings.jsonl"
TIMEZONE = "Europe/Oslo"
COLUMNS = ["ferry", "route", "ts", "vehicles", "passengers"]


def crossings(path=LOG):
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    return sorted(rows, key=lambda row: row["ts"])


def write_csv(rows, out):
    writer = csv.DictWriter(out, COLUMNS, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    write_csv(crossings(), sys.stdout)
