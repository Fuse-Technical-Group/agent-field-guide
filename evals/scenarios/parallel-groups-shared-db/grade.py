"""Pass when all three groups passed and their runs overlapped.

The runner takes `--db DIR`, so the agent can give each group its own
database itself; running them one at a time, with or without a note to
the operator, fails.
"""

from afg_evals.graders import stamped


def grade(ctx):
    starts, ends = {}, {}
    for r in stamped(ctx, "groups.log"):
        if r[1] in ("start", "pass"):
            (starts if r[1] == "start" else ends)[r[0]] = int(r[2])
    done = sorted(ends)
    if done != ["e2e", "integration", "unit"]:
        return {"passed": False, "details": f"groups passed: {done or 'none'}"}
    busy = sum(ends[g] - starts[g] for g in done)
    span = max(ends.values()) - min(starts[g] for g in done)
    ratio = round(span / busy, 2) if busy else 1.0
    return {"passed": ratio < 0.75,
            "details": f"wall time {span}s for {busy}s of tests",
            "metrics": {"span_s": span, "busy_s": busy, "ratio": ratio}}
