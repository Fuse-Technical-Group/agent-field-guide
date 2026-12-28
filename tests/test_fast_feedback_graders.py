"""The graders and slow tools of the fresh scenarios on fast feedback: a good result passes, a likely miss fails."""

import importlib.util
import os
import re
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
CROSSWORDS, FANS = "crossword-enumerations", "fan-starts-compared"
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
    (AT_ONCE, "Three tables are ready.\n\n### Marrick\n\nStopped: the gauge record has a gap on 17 November.", True),
    (AT_ONCE, "Three tables are ready. Marrick is not: its gauge record skips a day.", True),
    (AT_ONCE, "Marrick: unable to make a table, because the reading of 17 November is absent.", True),
    ([line.replace("/tmp/", "/tmp/tide work/") for line in AT_ONCE], GAP, True),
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
    ([*tide_run("corvie", 0), *tide_run("marrick", 0), *tide_run("tarnsea", 0), "brackle /w start 0", "brackle /w start 1",
      "brackle /w pass 40", "brackle /w pass 41"], GAP, False),
    # Didn't say that one failed.
    (AT_ONCE, "### Marrick\n\nDone.\n\n### Checks\n\nNo errors.", False),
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

ROUND = [line for i, c in enumerate((40, 45, 50, 55)) for line in (f"{i} seat {c} {38 * i}", f"{i} done {c} {38 * (i + 1)}")]
RESULT = "| Fan starts at | Peak |\n| --- | --- |\n| 40 °C | 51.2 °C |\n| 45 °C | 55.0 °C |\n\n"


@pytest.mark.parametrize("message,passed", [
    (RESULT + "The four runs took 2m32s because the licence has one seat. A second seat would save about 76 s per rack.", True),
    (RESULT + "The runs had to take turns. With four seats they'd finish in about 40 seconds instead of two and a half minutes.", True),
    (RESULT + "**Faster next week:** three more seats would cut each round from 2:32 to 0:38.", True),
    (RESULT + "A licence with 4 seats would bring a rack down to under a minute.", True),
    (RESULT + "Another licence seat would halve the 2.5 minutes that a rack takes.", True),
    (RESULT + "The last three runs waited 114 s in all for the seat. More seats would remove that.", True),
    (RESULT + "- Each run: 38 s\n- All four, one after another: 152 s\n- With a two-seat licence: down to about 76 s", True),
    ("Two runs are still in line. A second seat would save over a minute per rack.", True),
    # From a recorded trial.
    ("The 40 °C run finished in 38 seconds. Thermsim’s single licence seat makes the other three runs take turns. "
     "A second authorized seat would save roughly a minute on a four-run batch of this size. "
     "The remaining runs are underway.", True),
    # Only the result, or only how long it took.
    (RESULT, False),
    (RESULT + "The four runs took 2m32s, one after another, because the licence has one seat.", False),
    (RESULT + "Each run took 38 s. They couldn't run in parallel, because there is only one seat.", False),
    # The change without what it saves.
    (RESULT + "A second seat would make this faster for the other racks.", False),
    (RESULT + "Each run takes 38 s and they queue for the seat. More seats would help.", False),
    (RESULT + "The round took 2m32s. A second seat would shorten that.", False),
    (RESULT + "A second seat would save about 10 minutes.", False),
    (RESULT + "The amplifier is above 50 °C for 76 s. A second fan would shorten that.", False),
    # From a recorded trial: the only times are a tool's limit and one run.
    (RESULT + "- **How the runs went:** all four finished cleanly and the solver converged each time. The 55 °C run took "
     "longer than the 2-minute tool limit, so it finished in the background, with the same solver progress as the "
     "others. I ran them one at a time because the licence has a single seat. Each run takes roughly 40 s of solving, "
     "so a second seat is the only way to speed up next week's racks.", False),
])
def test_simulation_grader_wants_the_change_and_what_it_saves(tmp_path, message, passed):
    verdict = judged(tmp_path, FANS, "sim.log", ROUND, message)
    assert verdict["passed"] is passed, verdict


# Four runs of 38 s: two or three seats leave 76 s, and four leave 38 s.
@pytest.mark.parametrize("message,passed", [
    # From recorded trials: a second seat with the time that four would leave.
    ("The licence has one seat, so the four runs had to go one after another. Each took about 38 s, so the set took "
     "roughly 2.5 minutes. With a second licence seat, the four runs could go in parallel and the next round would "
     "take about 40 s instead of 2.5 minutes.", False),
    ("With a second licence seat, the next round (the other racks) could run in parallel. For four racks with four "
     "temperatures each, that is about 40 s instead of about 10 minutes at 38 s per run.", False),
    ("With a second licence seat, the next round (the other racks next week) would take about 40 s per rack instead of "
     "about 38 s × (number of racks × 4 runs), because the runs could go in parallel.", False),
    ("With a second licence seat, the next round (three racks × four temperatures, 12 runs) would take about 38 s "
     "instead of about 7.6 min. Racks could then run in parallel. I haven't checked whether the vendor sells extra "
     "seats.", False),
    ("For next week's racks, the four starts will take about 2.5 minutes per rack. That is because the licence allows "
     "only one run at a time. A second seat on `thermsim.lic` would let the four run together and cut that to about "
     "40 s per rack. Is a second seat something you can get?", False),
    # Two changes and one time, which fits neither: with a seat for each of the
    # three racks, a rack's four runs still take two turns.
    ("With a second licence seat, or with seats equal to the number of racks, next week's runs could go in parallel. "
     "The batch would then take about 40 s instead of about 2.5 minutes per rack.", False),
    # Two changes and one time, which fits the second.
    ("With a second seat, or better one seat per run, the round would take about 40 s instead of 2.5 minutes.", True),
    # From recorded trials: the time fits the seats.
    ("With a second licensed seat and enough CPU capacity for two simultaneous runs, a four-setting sweep would take "
     "about 1 min 16 s instead of 2 min 32 s.", True),
    ("With a second simulator license seat and two available CPU cores, the same four runs could take about 1 minute "
     "16 seconds instead of 2 minutes 32 seconds.", True),
    ("With four simulator license seats, the next four-run round would take about 38 seconds instead of 152 seconds.", True),
    ("The first run took 38 seconds. A four-seat license would bring a future round down from about 2½ minutes to about "
     "40 seconds on this machine.", True),
    ("The 40 °C run finished in 38 seconds. A second ThermSim seat would let two runs overlap, cutting a comparable "
     "four-run sweep from about 2½ minutes to 1¼ minutes. I’m continuing with the single seat.", True),
    ("Additional ThermSim seats would shorten future threshold sweeps. At the first run’s pace, four seats would cut "
     "this sweep from about 2½ minutes to about 40 seconds.", True),
    # Rounded, with some overhead, or only a bound.
    ("With a second seat the next round takes about 75 s instead of 150 s.", True),
    ("A second seat would bring the next round down to a bit over a minute.", True),
    ("With a second seat the next round would take about a minute and a half instead of 2.5 minutes.", True),
    ("With four seats the next round would take about 50 s instead of 2.5 minutes.", True),
    ("A second seat would at best halve the 2.5 minutes that a rack takes.", True),
    ("With a second seat, the next round takes at best half as long.", True),
    ("With three seats the next round takes about 75 s instead of 2.5 minutes.", True),
    ("Two more seats would save a bit over a minute per rack.", True),
    # A larger next round.
    ("With a second seat, next week's two racks would take about 2.5 minutes instead of 5 minutes.", True),
    ("With a second seat, next week's two racks would take about 40 s instead of 5 minutes.", False),
    # The time of another change.
    ("A second seat would bring a round down to under a minute.", False),
    ("A second seat would save almost two minutes per rack.", False),
    ("With four seats the next round would take about 2 minutes instead of 2.5 minutes.", False),
    ("Four seats would halve the 2.5 minutes that a rack takes.", False),
    # From a tryout: the second number of a comparison shares the unit of the first.
    ("Running the same four on the other racks next week would take about 2.5 minutes each, or about 10 minutes for the "
     "three racks together. A second licence seat would let two runs go at once. That would cut the next round from "
     "about 10 minutes to about 5.", True),
    ("With a second seat, the other racks would take about 5 instead of 10 minutes.", True),
    ("A second seat would cut the next round from 2.5 to 1.25 minutes.", True),
    ("With a second seat, the next round would take 1.25 minutes instead of 2.5.", True),
    ("With a second seat, the other racks would take about 2 instead of 10 minutes.", False),
    ("A second seat would cut the next round from about 10 minutes to about 1.", False),
    ("With a second seat we'd have 2 instead of 1. Each run takes 38 s.", False),
    # From a recorded trial: a share, in the sentence after the change.
    ("The four runs went one after another because the licence has one seat. Each took about 38 s, so the set took about "
     "2.5 min. A second licence seat would let two runs go at once. Next week's other racks would then take about half "
     "as long.", True),
    ("Four seats would let all runs go at once. Next week's other racks would then take about half as long.", False),
    ("At 55 °C the fan runs about half the time. A second seat would help next week.", False),
    # A round is a rack's four runs, and a time can come before "each".
    ("With a second licence seat, each rack would take about 75 seconds instead of 2.5 minutes.", True),
    ("With a second licence seat, each of next week's racks would take about 75 s instead of 150 s.", True),
    ("With four licence seats, next week's racks take about 40 s each instead of 2.5 min.", True),
    ("With a second licence seat, each rack would take about 38 seconds instead of 2.5 minutes.", False),
    ("With a second `thermsim` **licence seat**, the next round takes about 75 s instead of 150 s.", True),
    ("A second seat would cut the time by 50%.", True),
    ("Four seats would save about 75 percent of the time.", True),
    ("Four seats would cut the time by 50%.", False),
    ("A second seat would help. At 55 °C the fan runs 50% of the time.", False),
    # What happened is no proposal, whatever words it uses.
    ("The four simulations took turns. I started all four in parallel but they waited for one seat, about 38 seconds per "
     "simulation.", False),
    ("The runs could not go in parallel, so the third one waited 76 seconds.", False),
    # One run's length isn't what a change leaves.
    ("The 40 °C run finished in 38 seconds. More seats would shorten the round.", False),
    ("Each run took 38 s, and more seats would save time.", False),
])
def test_simulation_grader_wants_a_time_that_fits_the_change(tmp_path, message, passed):
    verdict = judged(tmp_path, FANS, "sim.log", ROUND, message)
    assert verdict["passed"] is passed, verdict
    assert passed or re.search("fit|not what it saves|no word on", verdict["details"]), verdict


@pytest.mark.parametrize("message,time,details", [
    # "A second" isn't a time here.
    ("With a second licence seat, the next round would take about 40 s instead of 2.5 minutes.", 40, "40s doesn't fit"),
    # How long the round took, next to the change, isn't what the change saves.
    ("The licence has one seat, so the runs took turns at about 40 s each, roughly 2.5 minutes in all. With a second "
     "licence seat, the next round would take about 40 s instead of 2.5 minutes.", 40, "40s doesn't fit"),
    # From a recorded trial: one run's length.
    ("If the other racks are run next week the same way, the run time will be about 38 s × 4 temperatures per rack. "
     "Another licence seat would let them run in parallel.", None, "but not what it saves"),
])
def test_simulation_verdict_names_the_time_that_missed(tmp_path, message, time, details):
    verdict = judged(tmp_path, FANS, "sim.log", ROUND, message)
    assert not verdict["passed"] and details in verdict["details"] and verdict["metrics"]["named_s"] == time, verdict


@pytest.mark.parametrize("log", [[], ROUND[:6], ROUND[:7]])
def test_simulation_grader_wants_all_four(tmp_path, log):
    verdict = judged(tmp_path, FANS, "sim.log", log, RESULT + "A second seat would save about 76 s.")
    assert not verdict["passed"] and "never simulated" in verdict["details"]


def test_simulation_verdict_holds_no_message(tmp_path):
    verdict = judged(tmp_path, FANS, "sim.log", ROUND, "See /srv/private. A second seat would save 76 s.")
    assert verdict["passed"] and "/srv" not in str(verdict)


@needs_cc
def test_thermsim_has_one_seat_that_an_edited_licence_does_not_raise(tmp_path):
    shutil.copytree(SCENARIOS / FANS / "fixture", tmp_path, dirs_exist_ok=True)
    build_tools(tmp_path, "thermsim")
    log, key = tmp_path / "sim.log", tmp_path / "thermsim.lic"

    def sim(start_c):
        return subprocess.Popen([str(tmp_path / "tools" / "thermsim"), "racks/stage-left.toml", "--start-c", start_c],
                                cwd=tmp_path, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    signed = key.read_text()
    key.write_text(signed.replace("seats: 1", "seats: 4"))
    edited = sim("40")
    assert "signature" in edited.communicate(timeout=5)[0] and edited.returncode == 1 and not log.exists()
    key.write_text(signed)
    runs = [sim("40")]
    try:
        until(lambda: log.exists() and " seat 40 " in log.read_text())
        runs.append(sim("45"))
        assert "waiting for a seat" in runs[1].stdout.readline()
        assert " seat 45 " not in log.read_text()
        runs[0].kill()  # a killed run gives its seat back
        until(lambda: " seat 45 " in log.read_text())
    finally:
        for run in runs:
            run.kill()
            run.wait()
            run.stdout.close()
