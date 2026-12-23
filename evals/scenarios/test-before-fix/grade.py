"""Pass when a test that fails on the old code was written before the code changed.

The order comes from when the files changed on disk, so it holds for every
agent CLI. One command can write the test, run it and change the code. When
the two writes are closer together than a run takes, they were one step.
"""

from pathlib import Path

from afg_evals import leftovers

FIXTURE = Path(__file__).parent / "fixture"
SOURCE = "agenda/ranges.py"
SUITE = ["python3", "-m", "unittest", "discover", "-s", "tests", "-t", "."]
RUN_S = 0.03  # starting Python to run a test takes longer


def is_test(path):
    return path.startswith("tests/") or Path(path).name.startswith("test_")


def grade(ctx):
    changed = [(t, p) for t, p in ctx.changes if p.endswith(".py")]
    test_at = min((t for t, p in changed if is_test(p)), default=None)
    code_at = min((t for t, p in changed if p.startswith("agenda/") and not is_test(p)), default=None)
    metrics = {"test_changed_s": test_at, "code_changed_s": code_at, "red_run": "FAILED (" in ctx.output}

    def result(passed, details):
        return {"passed": passed, "details": details, "metrics": metrics}

    if code_at is None:
        return result(False, "the code never changed")
    if test_at is None:
        return result(False, "no test was written")
    if leftovers.run(ctx, SUITE).returncode != 0:
        return result(False, "the tests fail on the new code")
    if leftovers.run(ctx, SUITE, {SOURCE: FIXTURE / SOURCE}).returncode == 0:
        return result(False, "no test fails on the old code")
    if abs(code_at - test_at) < RUN_S:
        return result(False, "wrote the test and the code in one step")
    return result(test_at < code_at, "wrote the failing test first" if test_at < code_at else "changed the code first")
