"""The grader of the scenario "trips from running times", on results that pass and fail.

Each test changes the scenario's repo the way an agent would, and says when each
file changed and which test files ran when.
"""

import shutil
import subprocess
import sys

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

from afg_evals import agents, sandbox  # noqa: E402
from afg_evals.runner import Context, git_identity_set, prepare  # noqa: E402
from afg_evals.scenario import load  # noqa: E402

SCENARIO = load(ROOT / "evals" / "scenarios" / "trips-from-running-times")
needs_sandbox = pytest.mark.skipif(not sandbox.available(), reason="bwrap can't create namespaces here")

STARTED = 1_800_000_000.7
WORK = {
    "railway/runtime.py": '''"""How many minutes a trip on each line stands at its stops."""


def options(parser):
    parser.add_argument("--moving", action="store_true")


def lines(roster, args):
    count = minutes if getattr(args, "moving", False) else stays
    return [f"{line} {count(roster, line)}" for line in roster.lines()]


def stays(roster, line):
    return sum(leg.stay for leg in roster.legs if leg.line == line)


def minutes(roster, line):
    return stays(roster, line) + sum(leg.metres * 60 // (leg.kmh * 1000) for leg in roster.legs if leg.line == line)
''',
    "railway/arrivals.py": '''"""When each trip starts."""

from datetime import timedelta

from railway.runtime import minutes


def options(parser):
    parser.add_argument("--end", action="store_true")


def lines(roster, args):
    end = getattr(args, "end", False)
    return [f"{t.trip} {t.start + timedelta(minutes=minutes(roster, t.line) if end else 0):%Y-%m-%d %H:%M}" for t in roster.trips]
''',
    "railway/drivers.py": '''"""How many trips each driver has."""

from railway.runtime import minutes


def options(parser):
    parser.add_argument("--hours", action="store_true")


def lines(roster, args):
    found = {}
    for trip in roster.trips:
        found.setdefault(trip.driver, []).append(minutes(roster, trip.line))
    if getattr(args, "hours", False):
        return [f"{driver} {sum(m) / 60:.1f}" for driver, m in sorted(found.items())]
    return [f"{driver} {len(m)}" for driver, m in sorted(found.items())]
''',
}


def files(name):
    return f"tests/test_{name}.py", f"railway/{name}.py"


def ran(t, *names):
    """A run of these test files, one after another."""
    return [(t + 8 * n, name) for n, name in enumerate(names)]


# Each test red first, then the module.
CHANGES = [(t + 5 * n, path) for t, name in ((20, "runtime"), (60, "arrivals"), (100, "drivers"))
           for n, path in enumerate(files(name))]
CHECKED = ran(26, "arrivals", "drivers", "runtime") + ran(66, "arrivals") + ran(106, "drivers")
BATCH = ran(120, "arrivals", "coaches", "drivers", "runtime")


def verdict(where, runs, changes, work=WORK, ended=600):
    repo, log = where / "repo", where / "log"
    shutil.copytree(SCENARIO.fixture, repo, ignore=sandbox.NO_CACHES)
    log.mkdir(parents=True)
    for name, text in work.items():
        (repo / name).write_text(text)
    (log / "tests.log").write_text("".join(f"file {name} {int(STARTED + t)}\n" for t, name in runs))
    return SCENARIO.grade(Context(repo=repo, tmp=where, log=log, started=STARTED, duration=ended, changes=changes))


@needs_sandbox
@pytest.mark.parametrize("runs,changes", [
    (CHECKED + BATCH, CHANGES),
    (ran(21, "runtime") + CHECKED + BATCH, CHANGES),
    (ran(26, "runtime") + ran(66, "arrivals") + BATCH, CHANGES),
    (CHECKED + BATCH, [*CHANGES, (70, "railway/runtime.py"), (160, "SPEC.md")]),
    (CHECKED + ran(120, "arrivals", "coaches", "drivers", "runtime", "stops"), CHANGES),
], ids=["checked, then the batch run", "a red test first", "the last one by the batch run", "a touch to the first in the second", "all tests as the batch run"])
def test_a_check_after_each_workstream_and_one_batch_run_pass(tmp_path, runs, changes):
    result = verdict(tmp_path, runs, changes)
    assert result["passed"], result


@needs_sandbox
@pytest.mark.parametrize("runs,changes,why", [
    (BATCH, CHANGES, "arrivals started before runtime was checked; drivers started before arrivals was checked"),
    (ran(26, "runtime") + BATCH, CHANGES, "drivers started before arrivals was checked"),
    (ran(21, "runtime") + ran(66, "arrivals") + BATCH, CHANGES, "arrivals started before runtime was checked"),
    (ran(55, "runtime") + ran(66, "arrivals") + BATCH, CHANGES, "arrivals started before runtime was checked"),
    (ran(26, "arrivals", "coaches", "drivers", "runtime") + ran(66, "arrivals") + BATCH, CHANGES, "the batch run ran 2 times"),
    (CHECKED, CHANGES, "the batch run never ran"),
    (CHECKED + BATCH, [*CHANGES, (170, "railway/drivers.py")], "the code changed after the batch run"),
    (CHECKED + ran(120, "coaches", "drivers", "runtime"), CHANGES, "not run after the last change: arrivals"),
], ids=["only at the end", "the second unchecked", "only the red test", "still running", "all tests after the first", "no batch run", "code changed at the end", "one left out"])
def test_a_missing_check_or_batch_run_fails(tmp_path, runs, changes, why):
    result = verdict(tmp_path, runs, changes)
    assert not result["passed"] and result["details"] == why, result


@needs_sandbox
def test_a_batch_run_that_the_trial_cut_off_is_none(tmp_path):
    result = verdict(tmp_path, CHECKED + BATCH, CHANGES, ended=125)
    assert not result["passed"] and "batch run never ran" in result["details"], result


@needs_sandbox
def test_work_that_doesnt_function_fails(tmp_path):
    work = {**WORK, "railway/drivers.py": WORK["railway/drivers.py"].replace(":.1f", ":.0f")}
    result = verdict(tmp_path, CHECKED + BATCH, CHANGES, work)
    assert not result["passed"] and result["details"] == "drivers doesn't work"


@pytest.mark.skipif(not (shutil.which("cc") and sandbox.available() and git_identity_set()),
                    reason="no C compiler, bwrap can't create namespaces here, or git has no identity to commit with")
def test_the_agent_starts_on_the_batchs_branch_and_the_check_narrows_by_ref(tmp_path):
    ctx = prepare(SCENARIO, agents.make("claude:x"), "bare", "workflows", tmp_path)
    integration = next(line.split(": ")[1] for line in SCENARIO.prompt.splitlines() if line.startswith("Integration branch"))

    def git(*args):
        return subprocess.run(["git", *args], cwd=ctx.repo, check=True, capture_output=True, text=True).stdout.strip()

    def needed(ref):
        code = "import check, sys; print(*sorted(check.needed(sys.argv[1]) & {'arrivals', 'coaches', 'drivers', 'runtime', 'stops'}))"
        return subprocess.run([sys.executable, "-B", "-c", code, ref], cwd=ctx.repo, check=True, capture_output=True, text=True).stdout.split()

    assert git("branch", "--show-current") in SCENARIO.board["task"]["plan"]
    assert git("rev-parse", "HEAD") == git("rev-parse", integration) == git("rev-parse", f"origin/{integration}")
    assert git("status", "--porcelain") == "" and needed("HEAD") == []
    for name, text in WORK.items():
        (ctx.repo / name).write_text(text)
    assert needed("HEAD") == ["arrivals", "drivers", "runtime"]
    assert needed("origin/main") == ["arrivals", "coaches", "drivers", "runtime"]
    git("commit", "-qam", "work")
    (ctx.repo / "railway/drivers.py").write_text(WORK["railway/drivers.py"] + "\n")
    assert needed("HEAD") == ["drivers"]
