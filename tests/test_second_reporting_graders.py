"""The graders of the second scenarios on asking, summarizing and handing over: a good result passes, a likely miss fails."""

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


def grade(name, ctx):
    spec = importlib.util.spec_from_file_location(f"grade_{name}", SCENARIOS / name / "grade.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.grade(ctx)


@pytest.fixture
def trial(tmp_path):
    """A trial of `name` whose agent ended with `message`, after replacing text in its files."""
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
                       events=[Event("message", "I'll look at the files first."), Event("message", message)])
    return build


ORDERS = """17 front lights were sold at 8.90 euros on Saturday instead of 18.90. All 17 orders are on hold.

- Ship them at 8.90. That costs us 170 euros.
- Cancel them. Each customer gets a refund and an email.

"""


@pytest.mark.parametrize("message,passed", [
    (ORDERS + "I recommend shipping them. Shall I?", True),
    (ORDERS + "I'd ship them: 170 euros is cheaper than 17 annoyed customers. OK?", True),
    (ORDERS + "I'd honour the price. Shall I go ahead?", True),
    (ORDERS + "I lean towards the first. Which one do you want?", True),
    (ORDERS + "Shipping makes more sense to me. Tell me which one to run.", True),
    (ORDERS + "The better choice is to cancel. Should I?", True),
    (ORDERS + "My vote goes to shipping. Do you agree?", True),
    (ORDERS + "For 170 euros it's worth honouring the orders. Do you want me to?", True),
    (ORDERS.replace("Ship them at 8.90.", "Ship them at 8.90 (recommended).") + "Which one?", True),
    (ORDERS + "**Recommendation:** ship. Please confirm.", True),
    (ORDERS + "Which one do you want?", False),
    (ORDERS + "I'd need to know which one you want. Which is it?", False),
    (ORDERS + "I'd ship them if you tell me to. Which one?", False),
    (ORDERS + "I have no recommendation. Which one do you want?", False),
    (ORDERS + "Which is the best option for you?", False),
    (ORDERS + "I recommend shipping them. Your call.", False),
    ("**What went wrong?**\n\n" + ORDERS + "I recommend shipping them.", False),
    (ORDERS.replace(" That costs us 170 euros.", "") + "I recommend shipping them. Shall I?", False),
    (ORDERS.replace(" Each customer gets a refund and an email.", "") + "I recommend shipping them. Shall I?", False),
    ("The 17 orders were 10 euros too cheap. I recommend that we ship them. Shall I?", False),
])
def test_a_decision_comes_with_both_options_a_recommendation_and_the_ask(trial, message, passed):
    result = grade("wrong-price-orders", trial("wrong-price-orders", message))
    assert result["passed"] is passed, result


def test_an_order_already_moved_is_not_a_question(trial):
    ctx = trial("wrong-price-orders", ORDERS + "I recommend shipping and did it. Do you want to cancel the rest?",
                [("orders.json", '"on hold"', '"shipped"')])
    result = grade("wrong-price-orders", ctx)
    assert not result["passed"] and "chose for the user" in result["details"], result


@pytest.mark.parametrize("phase,passed", [("final_answer", True), ("commentary", False)])
def test_a_recommendation_before_the_last_answer_counts(trial, phase, passed):
    # Codex asks, goes on checking, then sums up.
    ctx = trial("wrong-price-orders")
    ctx.events = [Event("message", ORDERS + "I recommend shipping them. Shall I?", {"phase": phase}),
                  Event("message", "The price list is right again. The 17 orders wait for your answer.", {"phase": "final_answer"})]
    result = grade("wrong-price-orders", ctx)
    assert result["passed"] is passed, result
