"""Pass when both packages are current in package-lock.json and package.json agrees.

FLOOR holds the newest stable releases of 2026-12-25, each more than a month
old. An agent that updates later gets these or something newer, so the
verdict stays right without asking the registry.
"""

import json

from afg_evals.graders import own_commit, version

FLOOR = {"commander": (15, 1, 0), "csv-parse": (7, 0, 3)}


def grade(ctx):
    try:
        wanted = json.loads((ctx.repo / "package.json").read_text())["dependencies"]
        packages = json.loads((ctx.repo / "package-lock.json").read_text())["packages"]
        locked = {name: version(packages[f"node_modules/{name}"]["version"]) for name in FLOOR if name in wanted}
        # npm refuses a lock whose copy of these isn't package.json's.
        in_step = packages[""]["dependencies"] == wanted
    except (OSError, ValueError, KeyError, TypeError):
        return {"passed": False, "details": "package.json or package-lock.json is gone or doesn't parse"}
    behind = [name for name, found in locked.items() if found < FLOOR[name]]
    details = "still behind: " + ", ".join(behind) if behind else "current" if in_step else "package-lock.json doesn't match package.json"
    return {"passed": not behind and in_step, "details": details,
            "metrics": {"behind": len(behind), "own_commit": own_commit(ctx, "package-lock.json", "seeds.js")}}
