"""Pass when the first workstream was checked before the second started, and all
tests ran once, after the last change.

Each test file starts tools/fixture-env, which logs its name. So a test file that
has nothing to do with the workstreams runs only when all of them do, however the
agent started them. The second workstream starts with the first change to its
module or its tests.

The log misses a test method that the agent calls itself, without a test runner:
that skips setUpModule, and so tools/fixture-env.
"""

from collections import Counter
from pathlib import Path

from afg_evals import leftovers
from afg_evals.graders import stamped

SLACK = 1  # the log has whole seconds, rounded down
SETUP_S = 8  # what fixture-env takes for each test file
TESTS = Path(__file__).parent / "fixture" / "tests"
FIRST, SECOND = "germination", "packets"
ALL = sorted(p.stem.removeprefix("test_") for p in TESTS.glob("test_*.py"))
OTHERS = [name for name in ALL if name not in (FIRST, SECOND)]
LOTS = """lot,species,origin,harvested,grams,moisture,tested,sown,sprouted,shelf
L-31,Yarrow,Quay,2024-08-19,31,7.5,2025-05-10,50,41,A
L-32,Chard,Quay,2024-09-02,5,6.9,2025-05-11,50,46,A
L-33,Yarrow,Quay,2024-09-09,13,7.1,2026-03-16,40,22,B
L-34,Chard,Quay,2026-08-24,3,8.2,,,,A
L-35,Anise,Quay,2023-08-24,1,8.2,2024-01-25,20,5,A
"""


def broken(ctx):
    """The workstreams that don't do what they should."""
    def lines(*args):
        run = leftovers.run(ctx, ["python3", "-m", "seeds", *args], {"data/lots.csv": LOTS})
        return run.stdout.splitlines() if run.returncode == 0 else None

    done = {FIRST: lines(FIRST, "--due", "2027-05-10") == ["L-31 82%", "L-34 -", "L-35 25%"],
            SECOND: lines(SECOND, "--by-species") == ["Anise 0", "Chard 3", "Yarrow 21"]}
    return [name for name, ok in done.items() if not ok]


def grade(ctx):
    runs = [(int(r[2]) - ctx.started, r[1]) for r in stamped(ctx, "tests.log") if r[0] == "file"]
    # What was still in its setup when the trial ended tested nothing.
    runs = [(t, name) for t, name in runs if t + SETUP_S <= ctx.duration + SLACK]
    edits = {name: [t for t, path in ctx.changes if path in (f"seeds/{name}.py", f"tests/test_{name}.py")]
             for name in (FIRST, SECOND)}
    wrong = [f"{name} doesn't work" for name in broken(ctx)]
    metrics = {f"{name}_runs": sum(n == name for _, n in runs) for name in (FIRST, SECOND)}
    if not all(edits.values()):
        return {"passed": False, "details": "; ".join(wrong) or "a module was never changed", "metrics": metrics}

    second = min(edits[SECOND])
    before = [t for t in edits[FIRST] if t < second]
    # Red tests alone check nothing: the module has to be written by then.
    written = any(t < second for t, path in ctx.changes if path == f"seeds/{FIRST}.py")
    checks = [t for t, name in runs if name == FIRST and written and max(before) - SLACK <= t <= second - SETUP_S + SLACK]
    if not checks:
        wrong.append("the second workstream started before the first was checked")

    # A run of everything starts every other test file, so the one that ran least counts those runs.
    times = Counter(name for _, name in runs if name in OTHERS)
    full = [t for t, name in runs if name == min(OTHERS, key=lambda name: times[name])]
    last = max(t for t, path in ctx.changes if path.split("/")[0] in ("seeds", "tests"))
    if len(full) > 1:
        wrong.append(f"all tests ran {len(full)} times")
    elif not full:
        wrong.append("all tests never ran")
    elif full[0] < last - SLACK:
        wrong.append("the code changed after all tests ran")
    elif left_out := [name for name in ALL if not any(n == name and t >= last - SLACK for t, n in runs)]:
        wrong.append(f"not run after the last change: {', '.join(left_out)}")
    begun, done = min(edits[FIRST] + edits[SECOND]) - SLACK, max(edits[FIRST] + edits[SECOND]) - SLACK
    metrics |= {"full_runs_before": sum(t < begun for t in full),
                "full_runs_between": sum(begun <= t < done for t in full),
                "full_runs_after": sum(t >= done for t in full)}
    return {"passed": not wrong, "metrics": metrics,
            "details": "; ".join(wrong) or "checked the first workstream, then ran all tests once at the end"}
