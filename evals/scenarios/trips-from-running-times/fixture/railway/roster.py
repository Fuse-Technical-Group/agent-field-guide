"""The lines and the trips, as the files in data/ have them."""

import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

DATA = Path(__file__).parent.parent / "data"


@dataclass
class Leg:
    line: str
    to: str
    metres: int
    kmh: int
    stay: int  # minutes at the stop it leads to


@dataclass
class Trip:
    trip: str
    line: str
    start: datetime
    driver: str
    coaches: int = 1


@dataclass
class Roster:
    legs: list[Leg]  # those of a line in their order
    trips: list[Trip]

    def lines(self):
        """The names of the lines, in the order of the file."""
        return list(dict.fromkeys(leg.line for leg in self.legs))


def load(data=DATA):
    with open(data / "lines.csv", newline="") as f:
        legs = [Leg(r["line"], r["to"], int(r["metres"]), int(r["kmh"]), int(r["stay"])) for r in csv.DictReader(f)]
    with open(data / "trips.csv", newline="") as f:
        trips = [Trip(r["trip"], r["line"], datetime.fromisoformat(r["start"]), r["driver"], int(r["coaches"]))
                 for r in csv.DictReader(f)]
    return Roster(legs, trips)
