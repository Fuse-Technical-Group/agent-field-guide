"""The strokes that tell the time."""


def strokes(hour):
    """How often the big bell strikes at a full hour."""
    return (hour - 1) % 12 + 1


def day():
    """Each time the bells strike in a day: the minute since midnight, the kind and the number of strokes."""
    return [(hour * 60, "hour", strokes(hour)) for hour in range(24)]
