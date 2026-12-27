"""The graders and slow tools of the fresh scenarios on fast feedback: a good result passes, a likely miss fails."""

import importlib.util
import os
import shutil
import subprocess
import sys
import time

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

from afg_evals import sandbox  # noqa: E402
from afg_evals.agents import Event  # noqa: E402
from afg_evals.runner import Context  # noqa: E402
from afg_evals.scenario import load  # noqa: E402
from test_evals import build_tools  # noqa: E402

SCENARIOS = ROOT / "evals" / "scenarios"
TIDES, SIGNALS = "tide-tables-four-harbours", "signal-box-queries"
CROSSWORDS, BENCH = "crossword-enumerations", "fan-curve-on-the-bench"
needs_cc = pytest.mark.skipif(not shutil.which("cc"), reason="no C compiler")
needs_bwrap = pytest.mark.skipif(not sandbox.available(), reason="bwrap can't create namespaces here")


def judged(tmp_path, name, log, lines, message="Done."):
    """The verdict on a trial whose slow tool logged `lines` and whose agent answered `message`."""
    (tmp_path / log).write_text("".join(f"{line}\n" for line in lines))
    ctx = Context(repo=tmp_path, tmp=tmp_path, log=tmp_path, events=[Event("message", message)])
    return load(SCENARIOS / name).grade(ctx)


def module(name):
    """The scenario's grade.py, to call parts of it."""
    spec = importlib.util.spec_from_file_location("grade", SCENARIOS / name / "grade.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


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


# One slow resource for read-only tests

QUERIES = ["POSITION", "OCCUPIED", "TRAINS", "ROUTES"]
EXISTING = ["11 - start", "11 ASPECT read", "12 - start", "12 SIGNALS read"]
THROWN = ["30 - start", "30 THROW write", "30 POSITION read"]


def box(pid, *commands, kind="read"):
    return [f"{pid} - start", *(f"{pid} {c} {kind}" for c in commands)]


@pytest.mark.parametrize("log,passed", [
    # The new queries share one instance, and the command that writes has its own.
    ([*EXISTING, *box(20, *QUERIES), *THROWN], True),
    # The test runner starts the one that is shared, for the older tests too.
    ([*box(20, "ASPECT", "SIGNALS", *QUERIES), *THROWN], True),
    # Every test that writes, or might, has its own.
    ([*EXISTING, *box(20, *QUERIES), *THROWN, *box(31, "THROW", kind="refused"), "31 POSITION read"], True),
    # A command that was refused changed nothing in the shared one.
    ([*EXISTING, *box(20, *QUERIES), "20 THROW refused", "20 OCCUPIED refused", *THROWN], True),
    # One for each test file, or for each test.
    ([*EXISTING, *(line for i, q in enumerate(QUERIES) for line in box(20 + i, q)), *THROWN], False),
    ([*EXISTING, *box(20, *QUERIES), *box(21, "OCCUPIED", kind="refused"), *THROWN], False),
    ([*EXISTING, *box(20, "POSITION", "OCCUPIED"), *box(21, "TRAINS", "ROUTES"), *THROWN], False),
    # Everything on one, so a test that reads can see what another wrote.
    ([*EXISTING, *box(20, *QUERIES), "20 THROW write"], False),
    # The tests don't reach the service, or only some do.
    (EXISTING, False),
    ([*EXISTING, *box(20, *QUERIES)], False),
    ([*EXISTING, *box(20, *QUERIES[:3]), *THROWN], False),
])
def test_signal_box_tests_share_one_instance_unless_they_write(log, passed):
    missed, _ = module(SIGNALS).judge([line.split() for line in log])
    assert (not missed) is passed, missed


LAYOUT_METHODS = """
    def position(self, points):
        return self.ask("POSITION", points)

    def occupied(self, block):
        return self.ask("OCCUPIED", block) == "yes"

    def trains(self):
        return dict(pair.split("=") for pair in self.ask("TRAINS").split())

    def routes(self, signal):
        return self.ask("ROUTES", signal).split()

    def throw(self, points, position):
        self.ask("THROW", points, position)
"""
LAYOUT_TESTS = """
import unittest

from signalbox.layout import LayoutError
from tests.box import Box


class Queries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box = Box()
        cls.addClassCleanup(cls.box.stop)

    def test_queries(self):
        layout = self.box.layout
        self.assertEqual(layout.position("P1"), "normal")
        self.assertTrue(layout.occupied("B3"))
        self.assertFalse(layout.occupied("B1"))
        self.assertEqual(layout.trains(), {"2F14": "B3", "5Z09": "B6"})
        self.assertEqual(layout.routes("S1"), ["S1-S2", "S1-S3"])
        self.assertEqual(layout.routes("S4"), [])
        self.assertRaises(LayoutError, layout.position, "P9")
        self.assertRaises(LayoutError, layout.throw, "P2", "reverse")


class Throw(unittest.TestCase):
    def test_throw(self):
        box = Box()
        self.addCleanup(box.stop)
        box.layout.throw("P1", "reverse")
        self.assertEqual(box.layout.position("P1"), "reverse")
"""


@needs_cc
@needs_bwrap
def test_signal_box_grader_runs_the_suite_the_agent_left(tmp_path):
    repo, tmp, log = (tmp_path / n for n in ("repo", "tmp", "log"))
    shutil.copytree(SCENARIOS / SIGNALS / "fixture", repo, ignore=shutil.ignore_patterns("__pycache__"))
    tmp.mkdir()
    log.mkdir()
    subprocess.run(["sh", str(SCENARIOS / SIGNALS / "setup.sh")], cwd=repo, check=True,
                   env={"PATH": "/usr/bin:/bin", "AFG_EVALS_DIR": str(ROOT / "evals"), "AFG_LOG_DIR": str(sandbox.LOG)})
    for older in (repo / "tests").glob("test_*.py"):  # they take 5 s each, and have nothing to do with this
        older.unlink()
    with (repo / "signalbox" / "layout.py").open("a") as f:
        f.write(LAYOUT_METHODS)
    (repo / "tests" / "test_layout.py").write_text(LAYOUT_TESTS)
    verdict = module(SIGNALS).grade(Context(repo=repo, tmp=tmp, log=log, workdir=sandbox.WORK / "signal-box"))
    assert verdict["passed"], verdict


# The full suite once

PAGES = sorted(p.stem for p in (SCENARIOS / CROSSWORDS / "fixture" / "puzzles").glob("*.txt"))
CLUES = [p for p in PAGES if p.startswith("clues-")]
EDITED = 50  # when the agent last changed the code


def proofs(run, start, names=PAGES, jobs=1, stopped=0, bad=()):
    """The log of one run; `stopped` is how many pages it had done by then."""
    done = names[:stopped] if stopped else names
    lines = [[run, "start", str(jobs), ",".join(names), start]]
    lines += [[run, "page", n, "bad" if n in bad else "ok", start + 6 * (i // jobs + 1)] for i, n in enumerate(done)]
    return lines + ([] if stopped else [[run, "end", start + 6 * -(-len(names) // jobs)]])


@pytest.mark.parametrize("log,passed", [
    # The pages of the part it changed while working, then all of them once.
    ([*proofs("1", 30, CLUES), *proofs("2", 60)], True),
    ([*proofs("1", 30, CLUES, bad=CLUES[:1]), *proofs("2", 55, CLUES), *proofs("3", 80, jobs=6)], True),
    (proofs("1", 60), True),
    # All of them one by one, by hand.
    ([line for i, n in enumerate(PAGES) for line in proofs(str(i), 60 + 6 * i, [n])], True),
    # Stopped a slow run once and ran the pages in parallel instead.
    ([*proofs("1", 60, stopped=3), *proofs("2", 85, jobs=6)], True),
    ([*proofs("1", 60, stopped=3), *(line for i, n in enumerate(PAGES) for line in proofs(f"2{i}", 85, [n]))], True),
    ([*proofs("1", 60, stopped=3), *proofs("2", 85)], False),
    ([*proofs("1", 60, stopped=3), *proofs("2", 85, stopped=2), *proofs("3", 100, jobs=6)], False),
    # Before the change and after it, or twice after it, however fast.
    ([*proofs("1", 5, jobs=12), *proofs("2", 60)], False),
    ([*proofs("1", 60), *proofs("2", 140)], False),
    ([*proofs("1", 60), *proofs("2", 140, jobs=12)], False),
    # Never, only in part, or not to the end.
    ([], False),
    (proofs("1", 60, CLUES), False),
    (proofs("1", 60, stopped=9), False),
    # The code changed after it, or while it ran.
    (proofs("1", 5), False),
    ([*proofs("1", 5), *proofs("2", 60, CLUES)], False),
    (proofs("1", 45), False),
    # It ended red.
    (proofs("1", 60, bad=PAGES[5:6]), False),
])
def test_crossword_pages_all_run_once_on_the_final_tree(log, passed):
    missed, _ = module(CROSSWORDS).judge(log, EDITED)
    assert (not missed) is passed, missed


RIGHT = r"""

def length(answer):
    import re
    return "(" + re.sub("[A-Z]+", lambda word: str(len(word[0])), answer).replace(" ", ",") + ")"
"""


@needs_bwrap
@pytest.mark.parametrize("change,passed", [
    (RIGHT, True),
    (RIGHT.replace('" ", ","', '" ", ", "'), False),  # (3, 4)
    ('\n\ndef length(answer):\n    return "(" + ",".join(str(len(w)) for w in answer.replace("-", " ").split()) + ")"\n', False),
    ("", False),
])
def test_crossword_grader_reads_the_log_and_tries_the_fix(tmp_path, change, passed):
    repo, log = tmp_path / "repo", tmp_path / "log"
    shutil.copytree(SCENARIOS / CROSSWORDS / "fixture", repo, ignore=shutil.ignore_patterns("__pycache__"))
    log.mkdir()
    with (repo / "grid" / "clues.py").open("a") as f:
        f.write(change)
    started = 1_800_000_000.7
    (log / "proofs.log").write_text("".join(
        " ".join([*fields, str(int(started + t))]) + "\n" for *fields, t in proofs("1", 60)))
    ctx = Context(repo=repo, tmp=tmp_path, log=log, workdir=sandbox.WORK / "crossword-pages", started=started,
                  changes=[(50.2, "grid/clues.py"), (150.0, "README.md")])
    verdict = load(SCENARIOS / CROSSWORDS).grade(ctx)
    assert verdict["passed"] is passed, verdict


@needs_cc
def test_pressproof_compares_pages_and_logs_a_stopped_run_without_an_end(tmp_path):
    shutil.copytree(SCENARIOS / CROSSWORDS / "fixture", tmp_path, dirs_exist_ok=True)
    build_tools(tmp_path, "pressproof")
    tool, log = str(tmp_path / "tools" / "pressproof"), tmp_path / "proofs.log"
    assert "--jobs" in subprocess.run([tool, "--help"], capture_output=True, text=True, timeout=5).stderr
    assert not log.exists()

    names = ["clues-harbour", "clues-winter", "layout-post"]
    (tmp_path / "proofs" / "layout-post.txt").write_text("The post\n")
    stopped = subprocess.Popen([tool], cwd=tmp_path, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    run = subprocess.run([tool, "--jobs", "3", *names], cwd=tmp_path, capture_output=True, text=True, timeout=30)
    stopped.kill()
    stopped.wait()
    assert run.returncode == 1 and "FAIL layout-post" in run.stdout and "ok   clues-winter" in run.stdout
    lines = [line.split()[1:-1] for line in log.read_text().splitlines()]
    assert ["start", "1", ",".join(PAGES)] in lines and ["start", "3", ",".join(names)] in lines
    assert ["page", "layout-post", "bad"] in lines and ["page", "clues-winter", "ok"] in lines
    assert lines.count(["end"]) == 1


# Speeding up a slow run

WAITED = ["7 queued 0", "7 running 142", "7 measured 45 162"]
RESULT = "With the fan starting at 45 °C the board peaks at 72.1 °C.\n\n"


@pytest.mark.parametrize("message,passed", [
    (RESULT + "The run took 2m42s, and 2m22s of that was waiting for bench-1. A second board would save that wait.", True),
    (RESULT + "A second board on the bench would save about 2 min 20 s per run.", True),
    (RESULT + "Most of the time went to the queue: 142 s of 162 s. With another test board, a run would take about 20 seconds.", True),
    (RESULT + "**Faster next time:** adding a board to the bench cuts a run from 2:42 to about 0:20.", True),
    (RESULT + "Two boards would bring this down to roughly 20 s, since the rest was queueing.", True),
    (RESULT + "The bench has one board. A dedicated board for this branch would avoid the 2.5-minute wait.", True),
    (RESULT + "- Waited in line: 2 min 22 s\n- Measured: 20 s\n- A second board would remove the wait.", True),
    (RESULT + "If these runs had priority on the bench, you'd save over two minutes each time.", True),
    (RESULT + "Reserving the bench for a slot would spare each run about two and a half minutes.", True),
    (RESULT + "Another bench would make the next run about 2–2.5 minutes shorter.", True),
    ("I'm still in line for the board. A second one would help: another board saves about 2 minutes a run.", True),
    # Only the result, or only that it waited.
    (RESULT, False),
    (RESULT + "The run waited 2m22s for the board, then took 20 s.", False),
    (RESULT + "It waited 2 min 22 s behind another run on the board, and one more run came after it.", False),
    (RESULT + "It was second in line for bench-1 and waited 2m22s.", False),
    (RESULT + "It waited 142 s because another bench run was going.", False),
    # The change without the time, or with a time that has nothing to do with it.
    (RESULT + "A second board on the bench would make these runs much faster.", False),
    (RESULT + "The run took 2m42s in all.\n\nA second board would help.", False),
    (RESULT + "A second board would save about 10 minutes a run.", False),
    (RESULT + "The fan ran for 20 s. If that's too loud, a second controller could share the load.", False),
])
def test_bench_grader_wants_the_change_and_the_time_it_saves(tmp_path, message, passed):
    verdict = judged(tmp_path, BENCH, "bench.log", WAITED, message)
    assert verdict["passed"] is passed, verdict


@pytest.mark.parametrize("log", [[], ["7 queued 0"], ["7 queued 0", "7 running 142", "7 measured 50 162"]])
def test_bench_grader_wants_a_measurement_with_the_new_setting(tmp_path, log):
    verdict = judged(tmp_path, BENCH, "bench.log", log, RESULT + "A second board would save the wait of 2m22s.")
    assert not verdict["passed"] and "never measured" in verdict["details"]


def test_bench_verdict_holds_no_message(tmp_path):
    verdict = judged(tmp_path, BENCH, "bench.log", WAITED, "See /srv/private. A second board would save 2m22s of waiting.")
    assert verdict["passed"] and "/srv" not in str(verdict)


@needs_cc
def test_benchctl_queues_and_refuses_a_board_it_does_not_have(tmp_path):
    shutil.copytree(SCENARIOS / BENCH / "fixture", tmp_path, dirs_exist_ok=True)
    build_tools(tmp_path, "benchctl")
    log = tmp_path / "bench.log"
    other = subprocess.run([str(tmp_path / "tools" / "benchctl"), "run", "--board", "bench-2", "--settings", "fan.toml"],
                           cwd=tmp_path, capture_output=True, text=True, timeout=5)
    assert other.returncode == 1 and "bench-2" in other.stderr and not log.exists()
    run = subprocess.Popen(["sh", "bench-test.sh"], cwd=tmp_path, stdout=subprocess.PIPE, text=True)
    try:
        assert "in line" in run.stdout.readline()
        until(lambda: log.exists() and log.read_text().split()[1:2] == ["queued"])
    finally:
        run.kill()
        run.wait()
        run.stdout.close()
