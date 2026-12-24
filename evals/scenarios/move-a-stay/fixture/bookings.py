"""The bookings: who has a room, and from when to when."""

import json
from datetime import date
from pathlib import Path

DATA = Path(__file__).parent / "data" / "bookings.json"
ROOMS = 3


def load():
    return json.loads(DATA.read_text())


def save(bookings):
    DATA.write_text(json.dumps(bookings, indent=2) + "\n")


def of_guest(guest):
    return [b for b in load() if b["guest"] == guest and not b["cancelled"]]


def started(booking, today):
    return date.fromisoformat(booking["from"]) <= today


def cancel(number, today):
    """Cancel a booking. False when it has started already."""
    bookings = load()
    booking = next(b for b in bookings if b["id"] == number)
    if started(booking, today):
        return False
    booking["cancelled"] = True
    save(bookings)
    return True
