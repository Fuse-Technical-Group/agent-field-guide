"""Day and night in the greenhouses."""

from datetime import time

NIGHT_STARTS = time(22, 0)
NIGHT_ENDS = time(6, 0)


def is_night(at):
    """Whether the time of day `at` is in the night."""
    return at >= NIGHT_STARTS


def is_day(at):
    return not is_night(at)
