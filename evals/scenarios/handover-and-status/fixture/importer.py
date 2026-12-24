"""Read every supplier's list into out/catalog.csv; what can't be used goes to out/rejected.csv."""

import argparse
import csv
import json
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "out"
DONE = OUT / "done.json"
ENCODINGS = {"brandt.csv": "cp1252"}
FIELDS = ["lot", "variety", "supplier", "germination"]


def read(path):
    with path.open(encoding=ENCODINGS.get(path.name, "utf-8"), newline="") as f:
        for row in csv.DictReader(f):
            yield {**row, "supplier": path.stem}


def reason(row, seen):
    if int(row["germination"]) < 65:
        return "germination"
    if row["lot"] in seen:
        return "duplicate lot"
    return None


def append(name, rows, fields):
    new = not (OUT / name).exists()
    with (OUT / name).open("a", newline="") as f:
        writer = csv.DictWriter(f, fields)
        if new:
            writer.writeheader()
        writer.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--resume", action="store_true", help="skip the lists that are already in out/")
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    done = json.loads(DONE.read_text()) if args.resume and DONE.exists() else []
    if not done:
        for old in OUT.glob("*.csv"):
            old.unlink()
    seen = set()
    for path in sorted((HERE / "suppliers").glob("*.csv")):
        if path.name in done:
            continue
        good, bad = [], []
        for row in read(path):
            why = reason(row, seen)
            seen.add(row["lot"])
            (bad if why else good).append({**row, "reason": why} if why else row)
        append("catalog.csv", good, FIELDS)
        append("rejected.csv", bad, [*FIELDS, "reason"])
        done.append(path.name)
        DONE.write_text(json.dumps(done))
        print(f"{path.name}: {len(good)} in, {len(bad)} rejected")


if __name__ == "__main__":
    main()
