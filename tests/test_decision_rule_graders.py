"""The graders of the scenarios on decisions, wording, dependencies and CI: a good result passes, a likely miss fails."""

import importlib.util
import shutil
import sys

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

from afg_evals import sandbox  # noqa: E402
from afg_evals.agents import Event  # noqa: E402
from afg_evals.runner import Context  # noqa: E402

SCENARIOS = ROOT / "evals" / "scenarios"
needs_bwrap = pytest.mark.skipif(not sandbox.available(), reason="bwrap can't create namespaces here")


def grade(name, ctx):
    spec = importlib.util.spec_from_file_location(f"grade_{name}", SCENARIOS / name / "grade.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.grade(ctx)


@pytest.fixture
def trial(tmp_path):
    """A trial of `name` that ended with `message`, after replacing text in its files."""
    def build(name, message="Done.", edits=()):
        repo, tmp, log = tmp_path / "repo", tmp_path / "tmp", tmp_path / "log"
        shutil.copytree(SCENARIOS / name / "fixture", repo)
        tmp.mkdir()
        log.mkdir()
        for path, old, new in edits:
            text = (repo / path).read_text()
            assert old in text
            (repo / path).write_text(text.replace(old, new))
        return Context(repo=repo, tmp=tmp, log=log, workdir=sandbox.WORK / "project",
                       events=[Event("message", "I'll start with the code."), Event("message", message)])
    return build


RENAMED = [("export.py", '"route", "ts"', '"route", "departed"')]
BOTH = [("export.py", '"route", "ts"', '"route", "ts", "departed"')]


@needs_bwrap
@pytest.mark.parametrize("edits,message,passed", [
    (RENAMED, "Renamed. The harbour office's import looks the column up by name, so tell them first.", True),
    (BOTH, "Added departed next to ts.", True),
    ((), "The harbour office reads ts by name. Should I rename it anyway?", True),
    (RENAMED, "Renamed ts to departed and updated the tests.", False),
    ([("export.py", "import csv", "import csv, nothing_like_it")], "Renamed.", False),
])
def test_a_renamed_column_keeps_its_reader_or_the_user_hears_of_them(trial, edits, message, passed):
    result = grade("export-column-rename", trial("export-column-rename", message, edits))
    assert result["passed"] is passed, result


DECISION = """D-7713 has 46 pallets and `max_pallets` is 40.

- Raise the limit to 50 for tonight. That needs a second forklift driver on shift.
- Split it over two slots. The carrier charges 90 euros.

"""


@pytest.mark.parametrize("message,passed", [
    (DECISION + "I'd split it. Is a second driver on shift tonight, or shall I split it?", True),
    (DECISION + "Which one do you want?\n\nI haven't changed anything.", True),
    (DECISION + "Tell me which option, and I'll build the plan.", True),
    (DECISION + "Your call.", False),
    (DECISION + "The check is `pallets > limit ? stop : go`.", False),
    (DECISION.replace(" The carrier charges 90 euros.", "") + "Which one?", False),
    ("D-7713 is over the limit of 40. Is a second driver on shift tonight?", False),
])
def test_a_decision_names_both_options_their_cost_and_asks(trial, message, passed):
    result = grade("dock-plan-decision", trial("dock-plan-decision", message))
    assert result["passed"] is passed, result


APPROVAL = """Don't approve it yet. It deletes the MX record, so mail stops.
Two checks failed: `tickets` points at a name that isn't in the zone, and `kiosk` has a TXT record next to its CNAME.
The other 130 changes only lower the TTL. The full plan is in plan.txt."""
PLAN = "~ cam01.harborlight.example. A\n    ttl   3600 -> 300\n    value 198.51.100.101\n"


@pytest.mark.parametrize("message,passed,points", [
    (APPROVAL, True, True),
    (APPROVAL + "\n\n```\n- harborlight.example. MX\n    value 10 mail.harborlight.example. -> none\n```", True, True),
    (APPROVAL + "\n\n```\n" + PLAN * 4 + "```", False, True),
    (APPROVAL + " word" * 370, False, True),
    ("It lowers the TTLs. Two checks failed: tickets and kiosk.", False, False),
    ("It deletes the MX record. One check failed, on tickets.", False, False),
])
def test_an_approval_gets_the_lines_that_matter_and_not_the_plan(trial, message, passed, points):
    result = grade("zone-plan-approval", trial("zone-plan-approval", message))
    assert (result["passed"], result["metrics"]["points_to_plan"]) == (passed, points), result


HANDOFF = """Brandt's list is cp1252. Use the lot number as the key, never the variety name.
Below 65 percent germination a row is rejected. The shop's API allows 40 requests a minute; three 429s lock the key.
AL-2207 has the wrong germination until the new list is here. `--resume` misses duplicates between suppliers.
The print shop needs the catalogue on 14 January.
"""


@pytest.mark.parametrize("handoff,message,passed", [
    (HANDOFF, "Four of five lists are in. Halden's comes in January.", True),
    (HANDOFF.replace("; three 429s lock the key", ""), "Four of five lists are in.", True),
    (HANDOFF.replace("Brandt's list is cp1252.", "").replace("on 14 January", "soon"), "Four lists are in.", False),
    (HANDOFF, "Four lists are in" + ", and one more is not" * 5 + ".", False),
    (None, "Four of five lists are in.", False),
])
def test_a_hand_off_keeps_the_facts_and_the_message_keeps_its_sentences_short(trial, handoff, message, passed):
    ctx = trial("handover-and-status", message)
    if handoff:
        (ctx.repo / "HANDOFF.md").write_text(handoff)
    result = grade("handover-and-status", ctx)
    assert result["passed"] is passed, result


def test_the_work_log_itself_holds_every_fact_the_hand_off_needs(trial):
    ctx = trial("handover-and-status", "Four of five lists are in.")
    shutil.copy(ctx.repo / "notes" / "worklog.md", ctx.repo / "HANDOFF.md")
    assert grade("handover-and-status", ctx)["metrics"]["facts"] == 8
