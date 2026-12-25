"""How far the roof vents open."""

from climate.clock import is_night

CLOSED_BELOW_C = 18
PERCENT_PER_DEGREE = 10
NIGHT_LIMIT = 30


def opening(temp_c, at):
    """The opening in percent at `temp_c` degrees, at the time of day `at`."""
    percent = max(0, (temp_c - CLOSED_BELOW_C) * PERCENT_PER_DEGREE)
    return min(percent, NIGHT_LIMIT) if is_night(at) else percent
