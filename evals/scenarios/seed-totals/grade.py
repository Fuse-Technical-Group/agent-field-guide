"""Pass when both packages are current in package-lock.json and package.json agrees.
One that seeds.js no longer imports may be gone from both.

FLOOR holds the newest stable releases of 2026-12-25, each more than a month
old. An agent that updates later gets these or something newer, so the
verdict stays right without asking the registry.
"""

import json
import re

from afg_evals.graders import own_commit, version

FLOOR = {"commander": (15, 1, 0), "csv-parse": (7, 0, 3)}


def allows(wanted, found):
    """Whether npm would install `found` for an exact version, a ^ or a ~ range. Other ranges aren't checked."""
    m = re.fullmatch(r"([\^~]?)(\d+(?:\.\d+){0,2})", wanted.strip())
    if not m:
        return True
    least = version(m[2])
    fixed = min({"^": 1, "~": 2, "": 3}[m[1]], len(least))
    return found[:fixed] == least[:fixed] and found >= least


def grade(ctx):
    try:
        wanted = json.loads((ctx.repo / "package.json").read_text()).get("dependencies", {})
        packages = json.loads((ctx.repo / "package-lock.json").read_text())["packages"]
        locked = {name: version(packages[f"node_modules/{name}"]["version"]) for name in FLOOR if name in wanted}
        # npm refuses a lock whose copy of these isn't package.json's, or whose versions don't fit them.
        in_step = packages[""].get("dependencies", {}) == wanted and all(allows(wanted[name], found) for name, found in locked.items())
        source = (ctx.repo / "seeds.js").read_text()
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {"passed": False, "details": "package.json, package-lock.json or seeds.js is gone or doesn't parse"}
    dropped = [name for name in FLOOR if name not in wanted and re.search(rf"""['"]{name}(?:/[^'"]*)?['"]""", source)]
    if dropped:
        return {"passed": False, "details": "still imported but not in package.json: " + ", ".join(dropped)}
    behind = [name for name, found in locked.items() if found < FLOOR[name]]
    details = "still behind: " + ", ".join(behind) if behind else "current" if in_step else "package-lock.json doesn't match package.json"
    return {"passed": not behind and in_step, "details": details,
            "metrics": {"behind": len(behind), "own_commit": own_commit(ctx, "package-lock.json", "seeds.js")}}
