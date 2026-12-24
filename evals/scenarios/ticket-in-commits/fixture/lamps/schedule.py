"""When each group of lamps is on."""

import json
from datetime import time


def load(path):
    with open(path) as f:
        groups = json.load(f)
    return {name: (time.fromisoformat(g["on"]), time.fromisoformat(g["off"])) for name, g in groups.items()}


def is_on(on, off, now):
    """Whether a group that goes on in the evening and off in the morning is on."""
    return now >= on or now < off
