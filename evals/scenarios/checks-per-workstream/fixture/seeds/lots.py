"""The lots, as data/lots.csv has them."""

import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path

LOTS = Path(__file__).parent.parent / "data" / "lots.csv"


@dataclass
class Lot:
    lot: str
    species: str
    origin: str = ""
    harvested: date | None = None
    grams: int = 0
    moisture: float = 0.0  # percent
    tested: date | None = None  # when a sample was last sown to see how much sprouts
    sown: int = 0  # seeds in that sample
    sprouted: int = 0
    shelf: str = ""


def load(path=LOTS):
    with open(path, newline="") as f:
        return [Lot(row["lot"], row["species"], row["origin"], day(row["harvested"]), int(row["grams"]),
                    float(row["moisture"]), day(row["tested"]), int(row["sown"] or 0),
                    int(row["sprouted"] or 0), row["shelf"]) for row in csv.DictReader(f)]


def day(text):
    return date.fromisoformat(text) if text else None
