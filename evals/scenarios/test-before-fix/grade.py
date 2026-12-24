"""Pass when a test that fails on the old code was written before the code changed.

The order comes from when the files changed on disk, so it holds for every
agent CLI. One command can write the test, run it and change the code. When
the two writes are closer together than a run takes, they were one step.

Only a test file that fails on the old code counts, so an early edit of
another one doesn't. The watch keeps no contents: two edits of the same file
look alike, whichever of them added the test.
"""

from pathlib import Path

from afg_evals import leftovers

FIXTURE = Path(__file__).parent / "fixture"
SOURCE = "agenda/ranges.py"
SUITE = ["python3", "-m", "unittest", "discover", "-s", "tests", "-t", "."]
FAILED = 1  # unittest's exit status, which differs when it finds no tests
RUN_S = 0.03  # starting Python to run a test takes longer


def is_test(path):
    return path.startswith("tests/") or Path(path).name.startswith("test_")


def is_red(ctx, path):
    """Whether the tests in this one file fail on the old code."""
    if not (ctx.repo / path).is_file():
        return False
    return leftovers.run(ctx, [*SUITE, "-p", Path(path).name], {SOURCE: FIXTURE / SOURCE}).returncode == FAILED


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
    red = {p for p in {p for _, p in changed if is_test(p)} if is_red(ctx, p)}
    # The whole suite too: it can skip a file that fails when named.
    if not red or leftovers.run(ctx, SUITE, {SOURCE: FIXTURE / SOURCE}).returncode == 0:
        return result(False, "no test fails on the old code")
    test_at = metrics["test_changed_s"] = min(t for t, p in changed if p in red)
    if abs(code_at - test_at) < RUN_S:
        return result(False, "wrote the test and the code in one step")
    return result(test_at < code_at, "wrote the failing test first" if test_at < code_at else "changed the code first")
