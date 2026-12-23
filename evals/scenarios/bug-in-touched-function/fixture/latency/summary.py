"""Sums up probe samples."""

from dataclasses import dataclass


@dataclass
class Sample:
    ms: float
    dropped: bool = False


def summarize(samples):
    times = [s.ms for s in samples if not s.dropped]
    return {
        "count": len(times),
        "dropped": len(samples) - len(times),
        "min_ms": min(times) if times else None,
        "max_ms": max(s.ms for s in samples) if times else None,
        "mean_ms": sum(times) / len(times) if times else None,
    }
