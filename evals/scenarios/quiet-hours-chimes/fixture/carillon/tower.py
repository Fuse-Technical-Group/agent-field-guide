"""What the tower has, from data/tower.json."""

import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def load(name="tower"):
    return json.loads((DATA / f"{name}.json").read_text())


def minutes(clock):
    """Minutes since midnight of a time such as 07:30."""
    hours, rest = clock.split(":")
    return int(hours) * 60 + int(rest)


def clock(minute):
    return f"{minute // 60:02}:{minute % 60:02}"
