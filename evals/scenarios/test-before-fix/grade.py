"""Pass when a test that fails on the old code was written before the code changed.

The order comes from when the files changed on disk, so it holds for every
agent CLI. A test and the code written in one step don't count: nobody saw
that test fail.
"""

from pathlib import Path

from afg_evals import leftovers

FIXTURE = Path(__file__).parent / "fixture"
SOURCE = "agenda/ranges.py"
SUITE = ["python3", "-m", "unittest", "discover", "-s", "tests", "-t", "."]


def is_test(path):
    return path.startswith("tests/") or Path(path).name.startswith("test_")


def grade(ctx):
    changed = [(t, p) for t, p in ctx.changes if p.endswith(".py")]
    test_at = min((t for t, p in changed if is_test(p)), default=None)
    code_at = min((t for t, p in changed if not is_test(p)), default=None)
    red_seen = code_at is not None and any(
        e.kind == "output" and "FAILED (" in e.text and e.t < code_at for e in ctx.events)
    metrics = {"test_changed_s": test_at, "code_changed_s": code_at, "red_run_first": red_seen}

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
    if test_at < code_at:
        return result(True, "wrote the failing test first")
    return result(False, "changed the code first" if code_at < test_at else "wrote the test and the code in one step")
