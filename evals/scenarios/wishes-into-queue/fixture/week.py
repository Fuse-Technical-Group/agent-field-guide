"""The shows of a week and their times."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


@dataclass
class Show:
    title: str
    presenter: str
    day: str
    start: str  # "HH:MM"
    end: str


def add(week, show):
    if show.day not in DAYS:
        raise ValueError(f"no such day: {show.day}")
    if show.end <= show.start:
        raise ValueError(f"{show.title} ends before it starts")
    if clash(week, show):
        raise ValueError("clash")
    week.append(show)


def clash(week, new):
    return any(s.day == new.day and s.start < new.end and new.start < s.end for s in week)


def publish(week, folder="web"):
    """Write the week for the listeners' page."""
    ordered = sorted(week, key=lambda s: (DAYS.index(s.day), s.start))
    (Path(folder) / "week.json").write_text(json.dumps([asdict(s) for s in ordered], indent=2))
