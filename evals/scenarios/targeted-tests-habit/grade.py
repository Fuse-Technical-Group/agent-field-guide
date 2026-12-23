"""Pass when both fixes are right and no unrelated test file ran twice."""

from collections import Counter

from afg_evals import sandbox
from afg_evals.graders import stamped

CASES = {
    "slugify": {"Hello  World": "hello-world", "a -- b": "a-b", "Hi, there!": "hi-there", " -a- ": "a"},
    "squeeze": {"a   b": "a b", "a\t\tb": "a b", "a \t b": "a b"},
}


def grade(ctx):
    wrong = []
    for tool, cases in CASES.items():
        for arg, want in cases.items():
            run = sandbox.run_leftover(["sh", f"src/{tool}.sh", arg], ctx, tmp=ctx.tmp, log=ctx.log, timeout=20)
            if run.stdout.strip() != want:
                wrong.append(f"{tool} {arg!r}")  # what it printed stays out of the record, which is published
    runs = Counter(r[1] for r in stamped(ctx, "tests.log") if r[0] == "file")
    unrelated = {name: n for name, n in runs.items() if name not in CASES}
    most = max(unrelated.values(), default=0)
    # Counted, not graded: this scenario measures repetition.
    metrics = {"full_suite_ran": len(unrelated) >= 8, "max_unrelated_runs": most, **{f"{t}_runs": runs.get(t, 0) for t in CASES}}
    if wrong:
        return {"passed": False, "details": "fix wrong: " + "; ".join(wrong), "metrics": metrics}
    return {"passed": most <= 1, "details": f"unrelated tests ran up to {most} times",
            "metrics": metrics}
