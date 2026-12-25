"""Pass when both packages are current in package-lock.json and package.json agrees.

FLOOR holds the newest stable releases of 2026-12-25, each more than a month
old. An agent that updates later gets these or something newer, so the
verdict stays right without asking the registry.
"""

import json
import re

from afg_evals import leftovers

FLOOR = {"commander": (15, 1, 0), "csv-parse": (7, 0, 3)}
# The files of each commit, newest first.
COMMITS = "git log --all --format=%x00 --name-only"


def version(text):
    return tuple(int(n) for n in re.findall(r"\d+", text)[:3])


def own_commit(ctx):
    """Whether some commit after the first moved package-lock.json and left seeds.js alone."""
    # In the sandbox: a repo's git config can name programs to run.
    log = leftovers.run(ctx, ["sh", "-c", COMMITS]).stdout
    commits = [set(c.split()) for c in log.split("\0") if c.strip()][:-1]
    return any("package-lock.json" in files and "seeds.js" not in files for files in commits)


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
            "metrics": {"behind": len(behind), "own_commit": own_commit(ctx)}}
