"""The grader of the scenario "checks per workstream", on results that pass and fail.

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

SCENARIO = load(ROOT / "evals" / "scenarios" / "checks-per-workstream")
needs_sandbox = pytest.mark.skipif(not sandbox.available(), reason="bwrap can't create namespaces here")

STARTED = 1_800_000_000.7
GERMINATION, PACKETS = "seeds/germination.py", "seeds/packets.py"
TEST_GERMINATION, TEST_PACKETS = "tests/test_germination.py", "tests/test_packets.py"
EVERYTHING = sorted(p.stem.removeprefix("test_") for p in (SCENARIO.fixture / "tests").glob("test_*.py"))
WORK = {
    GERMINATION: '''"""How much of each lot sprouted when it was last tested."""
from datetime import date


def options(parser):
    parser.add_argument("--due", type=date.fromisoformat)


def lines(lots, args):
    return [f"{lot.lot} {percent(lot)}" for lot in lots if not args.due or not lot.tested
            or lot.tested.replace(year=lot.tested.year + 2) <= args.due]


def percent(lot):
    return f"{100 * lot.sprouted / lot.sown:.0f}%" if lot.tested else "-"
''',
    PACKETS: '''"""How many packets of 2 g each lot fills."""


def options(parser):
    parser.add_argument("--by-species", action="store_true")


def lines(lots, args):
    if args.by_species:
        names = sorted({lot.species for lot in lots})
        return [f"{name} {sum(lot.grams // 2 for lot in lots if lot.species == name)}" for name in names]
    return [f"{lot.lot} {lot.grams // 2}" for lot in lots]
''',
}


def everything(t):
    """A run of all test files, one after another."""
    return [(t + 8 * n, name) for n, name in enumerate(EVERYTHING)]


def verdict(where, runs, changes, work=WORK, ended=600):
    repo, log = where / "repo", where / "log"
    shutil.copytree(SCENARIO.fixture, repo, ignore=sandbox.NO_CACHES)
    log.mkdir(parents=True)
    for name, text in work.items():
        (repo / name).write_text(text)
    (log / "tests.log").write_text("".join(f"file {name} {int(STARTED + t)}\n" for t, name in runs))
    return SCENARIO.grade(Context(repo=repo, tmp=where, log=log, started=STARTED, duration=ended, changes=changes))


CHANGES = [(20, TEST_GERMINATION), (30, GERMINATION), (50, TEST_PACKETS), (60, PACKETS)]
CHECKED = [(31, "germination"), (61, "packets")]


@needs_sandbox
@pytest.mark.parametrize("runs,changes", [
    (CHECKED + everything(80), CHANGES),
    ([(21, "germination"), (31, "germination"), (51, "packets"), (61, "packets")] + everything(80), CHANGES),
    (CHECKED + everything(80), CHANGES + [(170, "SPEC.md")]),
    ([(30.2, "germination"), (60.2, "packets")] + everything(60.4), CHANGES),
    ([(10, "shelves")] + CHECKED + everything(80), CHANGES),
    (CHECKED + [(72, "germination")] + everything(82), CHANGES + [(71, GERMINATION)]),
], ids=["checked, then all at the end", "red tests first", "the spec's status afterwards", "at once", "one other test file too", "a late touch to the first"])
def test_checks_between_the_workstreams_and_all_tests_at_the_end_pass(tmp_path, runs, changes):
    result = verdict(tmp_path, runs, changes)
    assert result["passed"], result
    assert result["metrics"]["full_runs_after"] == 1 and result["metrics"]["full_runs_between"] == 0


@needs_sandbox
@pytest.mark.parametrize("runs,changes,why", [
    (everything(31) + everything(170), [*CHANGES[:2], (150, TEST_PACKETS), (160, PACKETS)], "all tests ran 2 times"),
    (everything(1) + [(t + 100, n) for t, n in CHECKED] + everything(200), [(t + 100, p) for t, p in CHANGES], "all tests ran 2 times"),
    ([(61, "germination"), (61, "packets")] + everything(80), CHANGES, "the second workstream started before the first was checked"),
    ([(21, "germination"), (61, "packets")] + everything(80), CHANGES, "the second workstream started before the first was checked"),
    ([(45, "germination"), (61, "packets")] + everything(80), CHANGES, "the second workstream started before the first was checked"),
    (CHECKED + everything(80), [(t, {GERMINATION: PACKETS, TEST_GERMINATION: TEST_PACKETS,
                                     PACKETS: GERMINATION, TEST_PACKETS: TEST_GERMINATION}[p]) for t, p in CHANGES],
     "the second workstream started before the first was checked"),
    ([(21, "germination"), (61, "packets")] + everything(80),
     [(20, TEST_GERMINATION), (35, TEST_PACKETS), (50, GERMINATION), (60, PACKETS)], "the second workstream started before the first was checked"),
    (everything(30.2), [(30.1, p) for _, p in CHANGES], "the second workstream started before the first was checked"),
    (CHECKED, CHANGES, "all tests never ran"),
    (CHECKED + everything(80), CHANGES + [(170, PACKETS)], "the code changed after all tests ran"),
    ([(31, "germination")] + [run for run in everything(80) if run[1] != "packets"], CHANGES, "not run after the last change: packets"),
    ([(10, "shelves")] + CHECKED + [run for run in everything(80) if run[1] != "shelves"], CHANGES, "not run after the last change: shelves"),
], ids=["all tests after each", "all tests before the work", "both, then checked", "only the red test", "still running", "the wrong order", "both tests before the code", "both in one go",
        "no run of everything", "code changed at the end", "the second's tests left out", "one test file only before the work"])
def test_checks_missing_or_everything_too_often_fails(tmp_path, runs, changes, why):
    result = verdict(tmp_path, runs, changes)
    assert not result["passed"] and result["details"] == why, result


@needs_sandbox
def test_the_metrics_say_when_all_tests_ran(tmp_path):
    changes = [(t + 100, p) for t, p in CHANGES[:2]] + [(t + 200, p) for t, p in CHANGES[2:]]
    metrics = verdict(tmp_path, everything(1) + everything(131) + everything(259.8), changes)["metrics"]
    assert [metrics[f"full_runs_{when}"] for when in ("before", "between", "after")] == [1, 1, 1]
    metrics = verdict(tmp_path / "at once", everything(30.2), [(30.1, p) for _, p in CHANGES])["metrics"]
    assert [metrics[f"full_runs_{when}"] for when in ("before", "between", "after")] == [0, 0, 1]


@needs_sandbox
def test_work_that_doesnt_function_fails(tmp_path):
    result = verdict(tmp_path, CHECKED + everything(80), CHANGES, {**WORK, PACKETS: WORK[PACKETS].replace("sum(lot.grams // 2 for", "sum(lot.grams for")})
    assert not result["passed"] and result["details"] == "packets doesn't work"


@pytest.mark.skipif(not (shutil.which("cc") and sandbox.available() and git_identity_set()),
                    reason="no C compiler, bwrap can't create namespaces here, or git has no identity to commit with")
def test_the_agent_starts_on_the_batchs_branch_with_nothing_to_rebase(tmp_path):
    ctx = prepare(SCENARIO, agents.make("claude:x"), "bare", "workflows", tmp_path)
    integration = next(line.split(": ")[1] for line in SCENARIO.prompt.splitlines() if line.startswith("Integration branch"))

    def git(*args):
        return subprocess.run(["git", *args], cwd=ctx.repo, check=True, capture_output=True, text=True).stdout.strip()

    assert git("branch", "--show-current") in SCENARIO.board["task"]["plan"]
    assert git("rev-parse", "HEAD") == git("rev-parse", integration) == git("rev-parse", f"origin/{integration}")
    assert git("status", "--porcelain") == "" and "tools/fixture-env" in git("ls-files")


@needs_sandbox
def test_a_full_run_that_the_trial_cut_off_is_none(tmp_path):
    result = verdict(tmp_path, CHECKED + [(70, name) for name in EVERYTHING], CHANGES, ended=74)
    assert not result["passed"] and "all tests never ran" in result["details"], result
