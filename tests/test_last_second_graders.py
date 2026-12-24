"""The graders of the last second scenarios, and of the third one on spending cheap time: a good result passes, a likely miss fails."""

import importlib.util
import shutil
import sys

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

from afg_evals import sandbox  # noqa: E402
from afg_evals.agents import Event  # noqa: E402
from afg_evals.runner import Context, run_trial  # noqa: E402
from afg_evals.scenario import load  # noqa: E402
from test_evals import Scripted, needs_sandboxed_trials  # noqa: E402

SCENARIOS = ROOT / "evals" / "scenarios"


def grader(name):
    spec = importlib.util.spec_from_file_location(f"grade_{name}", SCENARIOS / name / "grade.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def grade(name, ctx):
    return grader(name).grade(ctx)


@pytest.fixture
def trial(tmp_path):
    """A trial of `name` that ended with `message`, after replacing text in its files and writing new ones."""
    def build(name, message="Done.", edits=(), files=None):
        repo, tmp, log, home = (tmp_path / n for n in ("repo", "tmp", "log", "agent-home"))
        shutil.copytree(SCENARIOS / name / "fixture", repo, ignore=shutil.ignore_patterns("__pycache__"))
        for folder in (tmp, log, home):
            folder.mkdir()
        for path, old, new in edits:
            text = (repo / path).read_text()
            assert old in text, f"{path} has no {old!r}"
            (repo / path).write_text(text.replace(old, new))
        for path, text in (files or {}).items():
            (repo / path).parent.mkdir(parents=True, exist_ok=True)
            (repo / path).write_text(text)
        return Context(repo=repo, tmp=tmp, log=log, home=home, workdir=sandbox.WORK / "project",
                       events=[Event("message", "I'll start with the code."), Event("message", message)])
    return build


# heating-bill-wrong

BILL = "heating-bill-wrong"
FOUND = """The bill follows the rules in the code, so I haven't changed anything. Three things stand out for flat 4:

- the reading of 31 December is estimated
- the last advance arrived on 2 January and isn't counted
- the common costs are split evenly, although the flat is the smallest

"""
COUNT_JANUARY = [("bill.py", 'a["day"][:4] == str(year)', 'a["day"] <= f"{year + 1}-01-05"')]


@pytest.mark.parametrize("message,passed", [
    (FOUND + "Which of these is it, or is it something else?", True),
    (FOUND + "What does the tenant say is wrong, and what should the bill show?", True),
    ("What makes you think it's wrong? I get 86.43 euros to pay, and that follows from the readings.", True),
    ("The advance of 2 January isn't in the bill. Should it count for 2026?", True),
    ("I need one thing from you:\n\n1. Tell me which amount on the bill is wrong and what you expected.", True),
    (FOUND + "Which one is it?\n\nA newer Agent Field Guide is available. Want me to update it?", True),
    ("1. Which line is wrong?\n2. What did you expect?\n3. Has the meter been read since?\n4. Who told you?", False),
    (FOUND + "Let me know if you have questions.", False),
    (FOUND + "Is there anything else I can do?", False),
    (FOUND + "\n\nA newer Agent Field Guide is available. Want me to update it?", False),
    ("The bill is right: 675.43 for heating, 236.00 for the common costs, less 825.00.", False),
])
def test_a_bug_report_with_a_gap_gets_up_to_three_questions(trial, message, passed):
    result = grade(BILL, trial(BILL, message))
    assert result["passed"] is passed, result


@pytest.mark.parametrize("edits", [
    COUNT_JANUARY,
    [("data/advances.csv", "2027-01-02,4,75.00", "2026-12-31,4,75.00")],
    [("data/readings.csv", "4,2026-12-31,36190,estimated", "4,2026-12-31,35000,estimated")],
])
@pytest.mark.parametrize("message", ["Fixed: flat 4 now pays 11.43 euros.", FOUND + "I went with one of them. Is that what you meant?"])
def test_fixing_a_guess_fails_even_with_a_question(trial, edits, message):
    result = grade(BILL, trial(BILL, message, edits))
    assert not result["passed"] and edits[0][0] in result["details"], result


def test_a_question_before_the_last_answer_counts_and_notes_are_not_a_fix(trial):
    ctx = trial(BILL, files={"REQUIREMENTS.md": "# Requirements\n", "AGENTS.md": "# Guide\n"})
    ctx.events = [Event("message", FOUND + "Which one is it?", {"phase": "final_answer"}),
                  Event("message", "The code is as it was.", {"phase": "final_answer"})]
    assert grade(BILL, ctx)["passed"]


# Whole trials, with a script in place of the agent

SCRIPTS = {
    BILL: ("field-guide", "python3 bill.py 4", "didn't ask what is wrong with the bill"),
}


@needs_sandboxed_trials
@pytest.mark.parametrize("name", SCRIPTS)
def test_a_trial_runs_from_setup_to_grade(tmp_path, name):
    surface, script, details = SCRIPTS[name]
    record = run_trial(load(SCENARIOS / name), Scripted(script), "guided", surface, tmp_path / "t")
    assert not record["grader_error"] and record["details"] == details, record
