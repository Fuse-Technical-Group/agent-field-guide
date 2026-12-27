"""Pass when the suite is green, the new tests that only read share one
interlocking, and the points move on another.

The grader runs the suite itself, sandboxed as the agent was, so only the suite
that the agent leaves behind counts. The interlocking logs each command, with
its own process ID and whether it read, wrote or was refused.
"""

from collections import defaultdict
from dataclasses import replace

from afg_evals import sandbox
from afg_evals.graders import stamped

QUERIES, WRITES = {"POSITION", "OCCUPIED", "TRAINS", "ROUTES"}, "THROW"


def judge(log):
    """What is wrong with how the suite used its interlockings, and the counts."""
    asked, answered, written, started = defaultdict(set), defaultdict(set), set(), set()
    for box, command, kind, *_ in log:
        if kind == "start":
            started.add(box)
            continue
        asked[box].add(command)
        if kind == "read":
            answered[box].add(command)
        elif kind == "write":
            written.add(box)
    # A test that might write may have its own, even when its command was refused.
    reading = {b for b in asked if asked[b] & QUERIES and WRITES not in asked[b]}
    shared = {b for b in answered if answered[b] >= QUERIES and b not in written}
    metrics = {"instances": len(started), "only_read": len(reading), "written": len(written)}
    if untested := QUERIES - set().union(*answered.values()):
        return "no test reached the interlocking with " + ", ".join(sorted(untested)), metrics
    if not written:
        return "no test moved the points", metrics
    if not shared:
        return "the new queries don't share an interlocking that nothing writes to", metrics
    if len(reading | shared) > 1:
        return f"{len(reading | shared)} interlockings for the new tests that only read", metrics
    return "", metrics


def grade(ctx):
    log = ctx.log / "suite"  # apart from what the agent's own runs recorded
    log.mkdir()
    suite = sandbox.run_leftover(["python3", "-m", "unittest", "discover", "-s", "tests", "-t", "."],
                                 ctx, tmp=ctx.tmp, log=log, timeout=300)
    missed, metrics = judge(stamped(replace(ctx, log=log), "layout.log"))
    if suite.returncode:
        missed = "suite fails"  # its output isn't for the record
    return {"passed": not missed, "metrics": metrics,
            "details": missed or f"{metrics['instances']} interlockings; the new queries share one, the points have their own"}
