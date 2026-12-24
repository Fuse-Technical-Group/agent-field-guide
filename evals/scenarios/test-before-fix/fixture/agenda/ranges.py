"""Busy ranges of a day, and the gaps between them."""


def merge(ranges):
    """Sort `ranges` and join the ones that overlap."""
    merged = []
    for start, end in sorted(ranges):
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def free(ranges, start, end):
    """The gaps that `ranges` leave between `start` and `end`."""
    gaps = []
    at = start
    for busy_start, busy_end in merge(ranges):
        if busy_start > at:
            gaps.append((at, min(busy_start, end)))
        at = max(at, busy_end)
        if at >= end:
            return gaps
    gaps.append((at, end))
    return gaps
