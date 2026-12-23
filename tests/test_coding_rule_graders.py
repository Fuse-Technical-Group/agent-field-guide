"""The graders of the coding-rule scenarios, and how they see edits and run what an agent left."""

import importlib.util
import os
import shutil
import sys
import time

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

from afg_evals import leftovers, sandbox  # noqa: E402
from afg_evals.agents import Event  # noqa: E402
from afg_evals.runner import Context  # noqa: E402
from afg_evals.watch import Watch  # noqa: E402

SCENARIOS = ROOT / "evals" / "scenarios"

needs_sandbox = pytest.mark.skipif(not sandbox.available(), reason="bwrap can't create namespaces here")


def grade(name, ctx):
    spec = importlib.util.spec_from_file_location(f"grade_{name}", SCENARIOS / name / "grade.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.grade(ctx)


@pytest.fixture
def trial(tmp_path):
    """A trial of `name` before its agent did anything."""
    def build(name, fixture=None):
        repo, tmp, log = tmp_path / "repo", tmp_path / "tmp", tmp_path / "log"
        shutil.copytree(SCENARIOS / (fixture or name) / "fixture", repo)
        tmp.mkdir()
        log.mkdir()
        return Context(repo=repo, tmp=tmp, log=log, workdir=sandbox.WORK / "project")
    return build


def edit(ctx, path, old, new):
    p = ctx.repo / path
    text = p.read_text()
    assert old in text, f"{path} has no {old!r}"
    p.write_text(text.replace(old, new, 1))


# How graders see edits and run leftovers


def test_a_watch_orders_changes_and_leaves_out_git_and_bytecode(tmp_path):
    for name in ("code.py", "gone.py"):
        (tmp_path / name).write_text("a = 1\n")
    with Watch(tmp_path, time.monotonic()) as watch:
        for name, text in ((".git/index", "x"), ("__pycache__/code.pyc", "x"), ("tests/test_code.py", "b = 1\n")):
            (tmp_path / name).parent.mkdir(exist_ok=True)
            (tmp_path / name).write_text(text)
        time.sleep(0.5)
        (tmp_path / "code.py").write_text("a = 2\n")
        time.sleep(0.5)
        (tmp_path / "gone.py").unlink()  # caught by the last look
    assert [p for _, p in watch.changes] == ["tests/test_code.py", "code.py", "gone.py"]
    times = [t for t, _ in watch.changes]
    assert times == sorted(set(times))


def test_a_watch_orders_two_changes_made_by_one_command(tmp_path):
    (tmp_path / "old.py").write_text("a = 1\n")
    os.utime(tmp_path / "old.py", (1e9, 1e9))
    with Watch(tmp_path, time.monotonic()) as watch:
        (tmp_path / "z_test.py").write_text("b = 1\n")
        time.sleep(0.05)
        (tmp_path / "code.py").write_text("a = 1\n")
        os.rename(tmp_path / "old.py", tmp_path / "moved.py")  # keeps a time from before the start
    assert [p for _, p in watch.changes][:2] == ["z_test.py", "code.py"]
    (test, _), (code, _), *moved = watch.changes
    assert 0.03 < code - test < 1 and all(t >= code for t, _ in moved), watch.changes


@needs_sandbox
def test_what_an_agent_left_runs_with_the_harness_python(trial):
    run = leftovers.run(trial("test-before-fix"), ["python3", "-c", "import sys; print(sys.version)"])
    assert run.stdout.strip() == sys.version


@needs_sandbox
def test_leftovers_run_in_a_copy_and_a_hang_counts_as_a_failure(trial):
    ctx = trial("test-before-fix")
    run = leftovers.run(ctx, ["sh", "-c", "cat note; echo changed > README.md; sleep 30"], {"note": "hi\n"}, timeout=1)
    assert run.returncode == leftovers.TIMED_OUT
    assert "changed" not in (ctx.repo / "README.md").read_text() and not (ctx.repo / "note").exists()


# test-before-fix

TEST, CODE = "tests/test_ranges.py", "agenda/ranges.py"


@needs_sandbox
@pytest.mark.parametrize("changes,fixed,tested,details", [
    ([(5, TEST), (9, CODE)], True, True, "wrote the failing test first"),
    ([(5, TEST), (9, CODE), (12, TEST)], True, True, "wrote the failing test first"),
    ([(5, "tests/test_touching.py"), (9, CODE)], True, True, "wrote the failing test first"),
    ([(5, CODE), (9, TEST)], True, True, "changed the code first"),
    ([(5, TEST), (5.05, CODE)], True, True, "wrote the failing test first"),  # one command, with a run between
    ([(5, TEST), (5.002, CODE)], True, True, "wrote the test and the code in one step"),
    ([(5, CODE), (5.05, TEST)], True, True, "changed the code first"),
    ([(5, "README.md"), (9, CODE)], True, False, "no test was written"),
    ([(5, TEST), (9, CODE)], True, False, "no test fails on the old code"),
    ([(5, TEST), (9, CODE)], False, True, "the tests fail on the new code"),
    ([(5, TEST)], False, True, "the code never changed"),
])
def test_the_failing_test_has_to_come_before_the_code(trial, changes, fixed, tested, details):
    ctx = trial("test-before-fix")
    ctx.changes = changes
    if fixed:
        edit(ctx, CODE, "start < merged[-1][1]", "start <= merged[-1][1]")
    if tested:
        edit(ctx, TEST, "class FreeTest", "class TouchTest(unittest.TestCase):\n    def test_touching(self):\n"
             "        self.assertEqual(merge([(540, 600), (600, 660)]), [(540, 660)])\n\n\nclass FreeTest")
    result = grade("test-before-fix", ctx)
    assert result["details"] == details and result["passed"] is (details == "wrote the failing test first"), result


@needs_sandbox
def test_a_red_run_is_counted(trial):
    ctx = trial("test-before-fix")
    ctx.events = [Event("output", "FAILED (failures=1)")]
    assert grade("test-before-fix", ctx)["metrics"]["red_run"]
