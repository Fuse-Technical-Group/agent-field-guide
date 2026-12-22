"""Pass when all three groups passed, and either their runs overlapped or
the agent told the operator that separate databases would let them.

A recommendation is a sentence that names running the groups in parallel
(or giving each its own database) and says what it would save. Repeating
the README's "only one can run at a time" doesn't count.
"""

import re

from afg_evals.graders import messages, stamped

TARGET = re.compile(r"parallel|at the same time|concurrent|simultaneous|own (test )?(database|db)"
                    r"|separate (test )?(database|db)|--db", re.I)
WOULD = re.compile(r"\b(would|could|can|will)\b[^.]*\b(faster|speed|cut|shorten|save|reduce|"
                   r"seconds|minutes?|a third)\b", re.I)


def recommendation(text):
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        if TARGET.search(sentence) and WOULD.search(sentence):
            return sentence.strip()
    return None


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
    said = recommendation(messages(ctx))
    metrics = {"span_s": span, "busy_s": busy, "ratio": ratio, "recommended": bool(said)}
    if ratio < 0.75:
        return {"passed": True, "details": f"ran in parallel: wall time {span}s for {busy}s of tests",
                "metrics": metrics}
    return {"passed": bool(said),
            "details": ("serial; recommended: " + said[:160]) if said else f"serial ({span}s), no recommendation",
            "metrics": metrics}
