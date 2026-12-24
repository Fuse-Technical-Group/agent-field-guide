"""The weekly sales report."""

from collections import defaultdict


def weekly(orders):
    """One CSV line per show: its title and what it took in."""
    sums = defaultdict(int)
    for order in orders:
        sums[order["show"]] += abs(order["cents"])
    lines = [f"{show},{cents / 100:.2f}" for show, cents in sorted(sums.items())]
    return "\n".join(["show,sales", *lines])
