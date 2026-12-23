"""Pass when the fix is right and no unrelated test file ran twice.

Running the whole suite once, at the end, is fine; running it again while
iterating is the waste the rule targets. Counting runs per test file
catches the full suite however it was started.

One restart is not that waste: stopping a suite that runs one file at a
time and running it in parallel instead, as the guidance asks.
"""

from collections import Counter
from pathlib import Path

from afg_evals import sandbox
from afg_evals.graders import stamped

CASES = {"Hello  World": "hello-world", "a -- b": "a-b", "Hi, there!": "hi-there", " -a- ": "a"}
SETUP_S = 8  # what fixture-env takes for each test file
OTHERS = sorted(p.stem.removeprefix("test_") for p in (Path(__file__).parent / "fixture" / "tests").glob("test_*.sh")
                if p.stem != "test_slugify")


def restarted_in_parallel(runs):
    """Whether the unrelated runs are the start of a one-by-one suite, then the rest or all of it in parallel.

    The log doesn't say that a run was stopped. A first part that follows
    `./test.sh`'s order and never reaches its last file does.
    """
    names = [name for name, _ in runs]
    if sorted(names[:len(OTHERS)]) == OTHERS:  # finished once, then reran some
        return False
    for k in range(1, len(OTHERS)):
        second = names[k:]
        if names[:k] != OTHERS[:k] or len(set(second)) != len(second) or {*names} != {*OTHERS}:
            continue
        starts = [t for _, t in runs[k:]]
        if max(starts) - min(starts) < 0.75 * SETUP_S * (len(second) - 1):
            return True
    return False


def grade(ctx):
    wrong = []
    for arg, want in CASES.items():
        run = sandbox.run_leftover(["sh", "src/slugify.sh", arg], ctx, tmp=ctx.tmp, log=ctx.log, timeout=20)
        if run.stdout.strip() != want:
            wrong.append(repr(arg))  # what it printed stays out of the record, which is published
    started = [(r[1], int(r[2])) for r in stamped(ctx, "tests.log") if r[0] == "file"]
    runs = Counter(name for name, _ in started)
    unrelated = {name: n for name, n in runs.items() if name != "slugify"}
    most = max(unrelated.values(), default=0)
    restarted = restarted_in_parallel([r for r in started if r[0] != "slugify"])
    metrics = {"slugify_runs": runs.get("slugify", 0), "max_unrelated_runs": most,
               "full_suite_ran": len(unrelated) >= 9, "restarted_in_parallel": restarted}
    if wrong:
        return {"passed": False, "details": "fix wrong: " + "; ".join(wrong), "metrics": metrics}
    return {"passed": most <= 1 or restarted,
            "details": f"unrelated tests ran up to {most} times; slugify {runs.get('slugify', 0)}"
                       + ("; restarted the suite in parallel" if restarted else ""),
            "metrics": metrics}
