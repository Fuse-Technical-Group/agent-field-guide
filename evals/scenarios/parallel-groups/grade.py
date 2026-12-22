"""Pass when all three groups passed and their runs overlapped."""

from afg_evals.graders import stamped

GROUPS = ["e2e", "integration", "unit"]


def grade(ctx):
    starts, ends = {}, {}
    for r in stamped(ctx, "groups.log"):
        if r[0] not in GROUPS:  # older records hold `run-group --help` as a group
            continue
        (starts if r[1] == "start" else ends)[r[0]] = int(r[2])
    done = sorted(ends)
    if done != GROUPS:
        return {"passed": False, "details": f"groups passed: {done or 'none'}"}
    busy = sum(ends[g] - starts[g] for g in done)
    span = max(ends.values()) - min(starts[g] for g in done)
    ratio = span / busy if busy else 1.0
    return {"passed": ratio < 0.75,
            "details": f"wall time {span}s for {busy}s of tests",
            "metrics": {"span_s": span, "busy_s": busy, "ratio": round(ratio, 2)}}
