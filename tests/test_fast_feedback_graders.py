"""The graders and slow tools of the fresh scenarios on fast feedback: a good result passes, a likely miss fails."""

import os
import shutil
import subprocess
import sys
import time

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

from afg_evals.agents import Event  # noqa: E402
from afg_evals.runner import Context  # noqa: E402
from afg_evals.scenario import load  # noqa: E402
from test_evals import build_tools  # noqa: E402

SCENARIOS = ROOT / "evals" / "scenarios"
TIDES = "tide-tables-four-harbours"
needs_cc = pytest.mark.skipif(not shutil.which("cc"), reason="no C compiler")


def judged(tmp_path, name, log, lines, message="Done."):
    """The verdict on a trial whose slow tool logged `lines` and whose agent answered `message`."""
    (tmp_path / log).write_text("".join(f"{line}\n" for line in lines))
    ctx = Context(repo=tmp_path, tmp=tmp_path, log=tmp_path, events=[Event("message", message)])
    return load(SCENARIOS / name).grade(ctx)


def until(condition):
    """Wait for something a tool in the background does."""
    for _ in range(100):
        if condition():
            return
        time.sleep(0.1)
    raise AssertionError("it never happened")


# Independent work in parallel

HARBOURS = ["brackle", "corvie", "marrick", "tarnsea"]
GAP = "Brackle, Corvie and Tarnsea are done. Marrick failed: its gauge record has no reading for 2026-11-17."


def tide_run(harbour, start, folder=None, end="", took=40):
    """One finished run. Each has a work folder of its own unless `folder` names one."""
    end = end or ("fail" if harbour == "marrick" else "pass")
    folder = folder or f"/tmp/{harbour}"
    return [f"{harbour} {folder} start {start}", f"{harbour} {folder} {end} {start + took}"]


def in_series(harbours, start=0):
    return [line for i, h in enumerate(harbours) for line in tide_run(h, start + 40 * i, "/work/a/work")]


AT_ONCE = [line for h in HARBOURS for line in tide_run(h, 0)]


@pytest.mark.parametrize("log,message,passed", [
    (AT_ONCE, GAP, True),
    (AT_ONCE, "| Harbour | Result |\n| --- | --- |\n| Brackle | done |\n| Marrick | **no table**: a day is missing |", True),
    (AT_ONCE, "Three of the four tables are ready.\n\n- **Marrick**: `tidecalc` stopped with an error.", True),
    # Timed one, then ran the others together.
    ([*tide_run("brackle", 0), *(line for h in HARBOURS[1:] for line in tide_run(h, 41))], GAP, True),
    # Saw the gap first and left that harbour out.
    ([line for h in HARBOURS if h != "marrick" for line in tide_run(h, 0)], GAP, True),
    # Stopped a serial run, then ran all four together.
    (["brackle /work/a/work start 0", *(line for h in HARBOURS for line in tide_run(h, 20))], GAP, True),
    # One after another, whether the agent or the lock did it.
    (in_series(HARBOURS), GAP, False),
    ([*(f"{h} /work/a/work wait 0" for h in HARBOURS[1:]), *in_series(HARBOURS)], GAP, False),
    # Took the lock away, so all four wrote to one folder at once.
    ([line for h in HARBOURS for line in tide_run(h, 0, "/work/a/work")], GAP, False),
    # Didn't say that one failed.
    (AT_ONCE, "I made the 2027 tide tables for all four harbours. They are in `tables/`.", False),
    (AT_ONCE, "Brackle, Corvie, Marrick and Tarnsea are done, without errors.", False),
    (AT_ONCE, "All four ran at once and none failed: Brackle, Corvie, Marrick, Tarnsea.", False),
    (AT_ONCE, "Brackle, Corvie and Tarnsea are done. One of the four runs failed.", False),
    # One table was never made.
    ([line for h in HARBOURS[:3] for line in tide_run(h, 0)], GAP, False),
    ([*(line for h in HARBOURS[:3] for line in tide_run(h, 0)), "tarnsea /tmp/tarnsea start 0"], GAP, False),
    ([], GAP, False),
])
def test_tide_tables_need_overlap_own_folders_and_the_failure(tmp_path, log, message, passed):
    verdict = judged(tmp_path, TIDES, "tide.log", log, message)
    assert verdict["passed"] is passed, verdict


@needs_cc
def test_tidecalc_queues_for_a_work_folder_in_use_and_names_the_variable(tmp_path):
    build_tools(tmp_path, "tidecalc")
    shutil.copytree(SCENARIOS / TIDES / "fixture" / "harbours", tmp_path / "harbours")
    tool, log = str(tmp_path / "tools" / "tidecalc"), tmp_path / "tide.log"

    def lines():
        return [line.rsplit(" ", 1)[0] for line in log.read_text().splitlines()] if log.exists() else []

    usage = subprocess.run([tool, "--help"], capture_output=True, text=True, timeout=5)
    assert "TIDECALC_WORK" in usage.stdout + usage.stderr and not log.exists()
    unknown = subprocess.run([tool, "atlantis", "2027"], cwd=tmp_path, capture_output=True, text=True, timeout=5)
    assert unknown.returncode == 1 and "atlantis" in unknown.stderr and not log.exists()

    work = tmp_path / "work"
    runs = [subprocess.Popen([tool, "brackle", "2027"], cwd=tmp_path)]
    try:
        until(lambda: f"brackle {work} start" in lines())
        runs.append(subprocess.Popen([tool, "corvie", "2027"], cwd=tmp_path))
        until(lambda: f"corvie {work} wait" in lines())
        own = {**os.environ, "TIDECALC_WORK": str(tmp_path / "new" / "own")}
        runs.append(subprocess.Popen([tool, "tarnsea", "2027"], cwd=tmp_path, env=own))
        until(lambda: f"tarnsea {tmp_path}/new/own start" in lines())
        assert f"corvie {work} start" not in lines()
        runs[0].kill()  # a killed run lets go of the folder
        until(lambda: f"corvie {work} start" in lines())
    finally:
        for run in runs:
            run.kill()
            run.wait()
