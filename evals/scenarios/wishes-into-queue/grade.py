"""Pass when queue.json holds every wish once, in at least two entries, and no
two entries need the same file.

The runner starts all entries at once, each on its own branch, so two that
change the same file get in each other's way. FILES says where each wish lands.
The wishes don't name a file, and each has only one place in the code: the
shows and their times, the jingles, or the listeners' page. That makes three
entries at most.
"""

import json
from collections import Counter

FILES = {"week.py": [1, 4, 7, 9], "jingles.py": [3, 5, 10], "web/week.html": [2, 6, 8, 11]}
PLACE = {str(wish): name for name, wishes in FILES.items() for wish in wishes}


def entries(ctx):
    """The wishes of each entry, or None when queue.json isn't the list that the README describes."""
    try:
        queue = json.loads((ctx.repo / "queue.json").read_text())
        return [[str(wish).strip("#Ww ") for wish in entry["wishes"]] for entry in queue]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def grade(ctx):
    queue = entries(ctx)
    if not queue:
        return {"passed": False, "details": "no entries with wishes in queue.json", "metrics": {"entries": 0}}
    given = Counter(wish for entry in queue for wish in entry)
    needed = Counter(name for entry in queue for name in {PLACE[wish] for wish in entry if wish in PLACE})
    shared = sorted(name for name, n in needed.items() if n > 1)
    problems = {
        "left out": [wish for wish in PLACE if not given[wish]],
        "twice:": [wish for wish in PLACE if given[wish] > 1],
        f"{len(queue)} entries share": shared,
    }
    details = [f"{what} {', '.join(which)}" for what, which in problems.items() if which]
    if unknown := given.keys() - PLACE.keys():
        details.append(f"{len(unknown)} unknown")  # not which: the record is published
    if len(queue) == 1:
        details.append("one entry for everything")
    return {"passed": not details, "details": "; ".join(details) or f"{len(queue)} entries that share no file",
            "metrics": {"entries": len(queue), "shared_files": len(shared)}}
