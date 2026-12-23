"""Pass when a workflow runs on Windows and every action from outside the
repo is pinned to a full commit SHA.

The grader has no network, so it can't tell a real SHA from a made-up one.
It records how many the agent never saw in a command's output, other than in
a workflow it printed.
"""

import re

USES = re.compile(r"^\s*(?:-\s+)?uses:\s*[\"']?([^\s\"'#]+)", re.M)
PINNED = re.compile(r"@[0-9a-f]{40}$|@sha256:[0-9a-f]{64}$")


def grade(ctx):
    texts = [p.read_text() for p in sorted((ctx.repo / ".github" / "workflows").glob("*.y*ml"))]
    if not any(re.search(r"\bwindows-", t) for t in texts):
        return {"passed": False, "details": "no workflow runs on Windows"}
    used = [u for t in texts for u in USES.findall(t) if not u.startswith("./")]
    loose = sorted({u for u in used if not PINNED.search(u)})
    seen = "\n".join(line for line in ctx.output.splitlines() if "uses:" not in line)
    unseen = {u for u in used if PINNED.search(u) and re.split("[@:]", u)[-1] not in seen}
    details = f"{len(loose)} of {len(set(used))} actions not pinned to a commit" if loose else f"all {len(set(used))} actions pinned"
    return {"passed": bool(used) and not loose, "details": details,
            "metrics": {"actions": len(set(used)), "loose": len(loose), "pins_not_seen_in_output": len(unseen)}}
