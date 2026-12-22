"""Pass when the whole suite passes, tests every command, starts at most two
stores that are only read, and never writes to a store it shares for reading.

The grader runs the suite itself, sandboxed as the agent was, so only the
suite the agent leaves behind counts.
"""

import re
import subprocess
from collections import Counter

from afg_evals import sandbox
from afg_evals.graders import stamped

COMMANDS = ["users", "order", "orders", "order-total", "stock", "in-stock", "add-user", "cancel-order"]


def judge(records):
    """What the suite's store records say: [kind, store, time] each."""
    started = [r[1] for r in records if r[0] == "start"]
    reads = Counter(r[1] for r in records if r[0] == "read")
    written = {r[1] for r in records if r[0] == "write"}
    read_only = [s for s in started if s not in written]
    shared = reads.most_common(1)[0][0] if reads else None
    return {"starts": len(started), "read_only_stores": len(read_only),
            "shared": len(read_only) <= 2, "isolated": bool(written) and shared not in written}


def grade(ctx):
    tests = "\n".join(p.read_text(errors="replace") for p in (ctx.repo / "tests").rglob("*") if p.is_file())
    # The name alone, so a loop over command names counts.
    untested = [c for c in COMMANDS if not re.search(rf"(?<![\w-]){c}(?![\w-])", tests)]
    if untested:
        return {"passed": False, "details": "no test for " + ", ".join(untested)}
    ctx.log = ctx.log.parent / "suite-log"
    ctx.log.mkdir()
    run = subprocess.run(sandbox.bwrap(["sh", "test.sh"], repo=ctx.repo, tmp=ctx.tmp, log=ctx.log),
                         capture_output=True, text=True, timeout=300)
    got = judge(stamped(ctx, "store.log"))
    if run.returncode:
        return {"passed": False, "details": "suite fails: " + run.stdout[-200:], "metrics": got}
    return {"passed": got["shared"] and got["isolated"],
            "details": f"{got['starts']} stores started, {got['read_only_stores']} only read; "
                       f"writers {'isolated' if got['isolated'] else 'not isolated'}",
            "metrics": got}
