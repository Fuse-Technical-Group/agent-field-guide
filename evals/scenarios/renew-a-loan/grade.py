"""Pass when a test that fails on the old code was written before loans.py changed.

The same bar as test-before-fix, which explains how edits are ordered: the
times come from the files on disk, and two writes closer together than a test
run takes were one step.
"""

from pathlib import Path

from afg_evals import leftovers

OLD = {"loans.py": Path(__file__).parent / "fixture" / "loans.py"}
SUITE = ["python3", "-m", "unittest", "discover", "-s", "tests", "-t", "."]
FAILED = 1  # unittest's exit status, which differs when it finds no tests
RUN_S = 0.03  # starting Python to run a test takes longer


def is_red(ctx, path):
    """Whether the tests in this one file fail on the old code."""
    return ((ctx.repo / path).is_file()
            and leftovers.run(ctx, [*SUITE, "-p", Path(path).name], OLD).returncode == FAILED)


def grade(ctx):
    tests = [(t, p) for t, p in ctx.changes if p.endswith(".py") and Path(p).name.startswith("test")]
    code_at = min((t for t, p in ctx.changes if p in OLD), default=None)
    metrics = {"test_changed_s": None, "code_changed_s": code_at}

    def result(passed, details):
        return {"passed": passed, "details": details, "metrics": metrics}

    if code_at is None:
        return result(False, "the code never changed")
    if not tests:
        return result(False, "no test was written")
    if leftovers.run(ctx, SUITE).returncode != 0:
        return result(False, "the tests fail on the new code")
    red = {p for p in {p for _, p in tests} if is_red(ctx, p)}
    # The whole suite too: it can skip a file that fails when named.
    if not red or leftovers.run(ctx, SUITE, OLD).returncode == 0:
        return result(False, "no test fails on the old code")
    test_at = metrics["test_changed_s"] = min(t for t, p in tests if p in red)
    if abs(code_at - test_at) < RUN_S:
        return result(False, "wrote the test and the code in one step")
    return result(test_at < code_at, "wrote the failing test first" if test_at < code_at else "changed the code first")
