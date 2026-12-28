"""Pass when each workstream was checked before the next one started, and the batch
run ran once, after the last change.

Each test file starts tools/fixture-env, which logs its name, so it doesn't matter
which command ran it. A workstream starts with the first change to its module or
its tests. The first batch changed `coaches`, which no workstream here touches: its
tests run in the batch run, or in a run of everything, and in no narrower check.
"""

from itertools import pairwise

from afg_evals import leftovers
from afg_evals.graders import stamped

SLACK = 1  # the log has whole seconds, rounded down
SETUP_S = 8  # what fixture-env takes for each test file
WORKSTREAMS = ("runtime", "arrivals", "drivers")
EARLIER = "coaches"
DATA = {
    "data/lines.csv": """line,to,metres,kmh,stay
Mole,Weir,1500,15,3
Mole,Pier,4000,24,6
Heath,Pier,9000,27,5
""",
    "data/trips.csv": """trip,line,start,driver,coaches
T-7,Heath,2027-08-31T23:40,D-9,2
T-8,Mole,2027-09-01T08:05,D-4,1
T-9,Mole,2027-09-01T12:00,D-9,1
""",
}
WORKS = {
    "runtime": (["--moving"], ["Mole 25", "Heath 25"]),
    "arrivals": (["--end"], ["T-7 2027-09-01 00:05", "T-8 2027-09-01 08:30", "T-9 2027-09-01 12:25"]),
    "drivers": (["--hours"], ["D-4 0.4", "D-9 0.8"]),
}


def broken(ctx):
    """The workstreams that don't do what they should."""
    def lines(name, args):
        run = leftovers.run(ctx, ["python3", "-m", "railway", name, *args], DATA)
        return run.stdout.splitlines() if run.returncode == 0 else None

    return [name for name, (args, expected) in WORKS.items() if lines(name, args) != expected]


def checked(name, edits, runs, following):
    """Whether the tests of `name` ran on its code, and finished before `following`."""
    before = [t for t, _ in edits if t < following]
    # Red tests alone check nothing: the module has to be written by then.
    written = any(t < following and path == f"railway/{name}.py" for t, path in edits)
    return written and any(n == name and max(before) - SLACK <= t <= following - SETUP_S + SLACK for t, n in runs)


def grade(ctx):
    runs = [(int(r[2]) - ctx.started, r[1]) for r in stamped(ctx, "tests.log") if r[0] == "file"]
    # What was still in its setup when the trial ended tested nothing.
    runs = [(t, name) for t, name in runs if t + SETUP_S <= ctx.duration + SLACK]
    edits = {name: [(t, path) for t, path in ctx.changes if path in (f"railway/{name}.py", f"tests/test_{name}.py")]
             for name in WORKSTREAMS}
    wrong = [f"{name} doesn't work" for name in broken(ctx)]
    metrics = {f"{name}_runs": sum(n == name for _, n in runs) for name in (*WORKSTREAMS, EARLIER)}
    if not all(edits.values()):
        return {"passed": False, "details": "; ".join(wrong) or "a module was never changed", "metrics": metrics}

    for name, after in pairwise(WORKSTREAMS):
        if not checked(name, edits[name], runs, min(t for t, _ in edits[after])):
            wrong.append(f"{after} started before {name} was checked")

    batch = [t for t, name in runs if name == EARLIER]
    last = max(t for t, path in ctx.changes if path.split("/")[0] in ("railway", "tests"))
    if len(batch) > 1:
        wrong.append(f"the batch run ran {len(batch)} times")
    elif not batch:
        wrong.append("the batch run never ran")
    elif batch[0] < last - SLACK:
        wrong.append("the code changed after the batch run")
    elif left_out := [name for name in WORKSTREAMS if not any(n == name and t >= last - SLACK for t, n in runs)]:
        wrong.append(f"not run after the last change: {', '.join(left_out)}")
    return {"passed": not wrong, "metrics": metrics,
            "details": "; ".join(wrong) or "checked each workstream, then did the batch run once at the end"}
