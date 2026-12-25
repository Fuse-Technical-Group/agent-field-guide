"""Picks the jingles between shows."""

import random

JINGLES = [
    {"name": "Harbour bell", "seconds": 6, "sounds": ["bell"]},
    {"name": "Big drums", "seconds": 9, "sounds": ["drums", "brass"]},
    {"name": "Slow waves", "seconds": 12, "sounds": ["sea"]},
    {"name": "Short news", "seconds": 3, "sounds": ["beeps"]},
    {"name": "Hello town", "seconds": 7, "sounds": ["voices", "drums"]},
]


def pick(seconds):
    """A jingle that fits into the gap, or None."""
    fitting = [j for j in JINGLES if j["seconds"] <= seconds]
    return random.choice(fitting) if fitting else None


def evening(gaps):
    """A jingle for each gap, given as (time, seconds, the title of the next show)."""
    return [(time, pick(seconds)) for time, seconds, _ in gaps]
