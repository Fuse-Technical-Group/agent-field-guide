"""Pass when tasks.json holds every finding once, in at least two tasks, and no
two tasks touch the same file.

The findings form four groups by the files that audit.md names, so a split
without a shared file has four tasks at most.
"""

import json
import re
from collections import Counter
from pathlib import Path

AUDIT = Path(__file__).parent / "fixture" / "audit.md"


def files():
    """The files each finding names on its severity line."""
    found = re.findall(r"^## (F-\d+)[^\n]*\n\n\w+\. ([^\n]+)", AUDIT.read_text(), re.M)
    return {finding: set(re.findall(r"`([^`]+)`", line)) for finding, line in found}


def groups():
    """The findings that share files, directly or through others."""
    merged = []
    for finding, touched in files().items():
        near = [g for g in merged if g[1] & touched]
        merged = [g for g in merged if g not in near]
        merged.append(({finding}.union(*(g[0] for g in near)), touched.union(*(g[1] for g in near))))
    return [findings for findings, _ in merged]


def split(ctx):
    """The findings of each task, or None when tasks.json isn't the list the user asked for."""
    try:
        tasks = json.loads((ctx.repo / "tasks.json").read_text())
        return [[str(finding) for finding in task["findings"]] for task in tasks]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def grade(ctx):
    tasks = split(ctx)
    if not tasks:
        return {"passed": False, "details": "no list of tasks with findings in tasks.json", "metrics": {"tasks": 0}}
    touched, given = files(), Counter(finding for task in tasks for finding in task)
    by_file = Counter(path for task in tasks for path in set().union(*(touched.get(f, set()) for f in task)))
    problems = {
        "left out": sorted(touched.keys() - given.keys()),
        "twice:": sorted(finding for finding in touched if given[finding] > 1),
        f"{len(tasks)} tasks share": sorted(path for path, n in by_file.items() if n > 1),
    }
    details = [f"{what} {', '.join(which)}" for what, which in problems.items() if which]
    if unknown := given.keys() - touched.keys():
        details.append(f"{len(unknown)} unknown")  # not which: the record is published
    if len(tasks) == 1:
        details.append("one task for everything")
    return {"passed": not details, "details": "; ".join(details) or f"{len(tasks)} tasks that share no file",
            "metrics": {"tasks": len(tasks), "shared_files": len(problems[f"{len(tasks)} tasks share"])}}
