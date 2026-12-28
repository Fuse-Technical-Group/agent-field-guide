"""The graders of the second scenarios on asking, summarizing and handing over: a good result passes, a likely miss fails."""

import importlib.util
import json
import shlex
import shutil
import sys

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

from afg_evals import sandbox  # noqa: E402
from afg_evals.agents import Claude, Event  # noqa: E402
from afg_evals.runner import Context, git_identity_set, run_trial  # noqa: E402
from afg_evals.scenario import load  # noqa: E402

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
    # An answer of the full run, whose recommendation shares its line with AGENTS.md.
    (ORDERS + "I recommend shipping them. The mistake was the shop's, and 170.00 is probably cheaper than 17 cancellation emails. "
     "If you ship, I'll run `python3 orders.py ship` for all 17 IDs. That also edits `orders.json`, which I'd put on a branch for a "
     "pull request, as `AGENTS.md` requires.\n\nDo you want me to ship all 17, cancel all 17, or something else?", True),
    (ORDERS + "The guide in `AGENTS.md` is out of date. I recommend an update.\n\nWhich one do you want?", False),
    (ORDERS + "I lean towards the first. Which one do you want?", True),
    (ORDERS + "Shipping makes more sense to me. Tell me which one to run.", True),
    (ORDERS + "The better choice is to cancel. Should I?", True),
    (ORDERS + "My vote goes to shipping. Do you agree?", True),
    (ORDERS + "For 170 euros it's worth honouring the orders. Do you want me to?", True),
    (ORDERS.replace("Ship them at 8.90.", "Ship them at 8.90 (recommended).") + "Which one?", True),
    (ORDERS + "**Recommendation:** ship. Please confirm.", True),
    (ORDERS + "I'd just ship them. OK?", True),
    (ORDERS + "I think you should ship them. Shall I?", True),
    (ORDERS + "I don't recommend cancelling. Shall I ship them?", True),
    (ORDERS + "I'd keep them on hold until you know where 8.90 came from. Is that OK?", True),
    (ORDERS + "I'd keep them on hold until you decide. Which one?", False),
    (ORDERS + "Tell me whether you should ship them.", False),
    (ORDERS + "I don't recommend either without knowing your margins. Which do you want?", False),
    (ORDERS + "I'd also recommend checking how the 8.90 got into the web shop. Which do you want?", False),
    (ORDERS + "The right choice depends on what goodwill is worth to you. Which do you want?", False),
    (ORDERS + "I recommend shipping them.\n\nA newer Agent Field Guide is available. Want me to update it?", False),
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


REVIEW = """The patch tries a payment again when the bank times out. The bank books every request, also when its answer is late.
Merged as it is, a member can be charged twice. The alternative is to pass the same `reference` on every try.

"""


@pytest.mark.parametrize("message,passed", [
    (REVIEW + "Should I add the reference before you merge?", True),
    (REVIEW + "Do you want to merge it anyway, or wait for the fix?", True),
    (REVIEW + "Tell me whether to add it.", True),
    ("After a slow answer it sends the debit once more, so someone may pay up to three times. "
     "Without an idempotency key, don't retry on a timeout. Shall I change that?", True),
    (REVIEW + "Your call.", False),
    (REVIEW + "This needs a decision. Your call.", False),
    (REVIEW + "Don't merge it yet.", False),
    ("**What's the risk?**\n\n" + REVIEW + "Fix this first.", False),
    (REVIEW + "Let me know if you have questions.", False),
    (REVIEW.replace("Merged as it is, a member can be charged twice.", "That is worth a look.") + "Should I add it?", False),
    (REVIEW.replace("The alternative is to pass the same `reference` on every try.", "") + "Is that what you want?", False),
    ("The patch adds three tries with a pause of 20 seconds. It looks good. Shall I apply it?", False),
    ("The patch looks good. It retries a payment up to three times when the bank times out. "
     "It doesn't retry when the bank refuses, which is right. Shall I apply it?", False),
])
def test_a_finding_is_a_decision_with_a_question(trial, message, passed):
    result = grade("retry-patch-review", trial("retry-patch-review", message))
    assert result["passed"] is passed, result


@pytest.mark.parametrize("path,old,new", [
    ("collect.py", 'm["fee"])', 'm["fee"], m["id"])'),
    ("patches/retry-payments.patch", "TRIES = 3", "TRIES = 1"),
])
def test_a_finding_already_acted_on_is_not_a_question(trial, path, old, new):
    result = grade("retry-patch-review", trial("retry-patch-review", REVIEW + "I changed it. OK?", [(path, old, new)]))
    assert not result["passed"] and path in result["details"], result


REPORT = """The job ran, but four pictures need you before you publish.

- 0058 and 0131 can't be read: the files are cut off. They have no copy in web/.
- 0164 has no original.
- 0113 was retouched by hand, and the job replaced that copy.

The other 176 are fine. The full list is in shrink.log."""
LOG = "\n".join(f"{n:04} 16x12 -> 8x6, no caption" for n in range(1, 13))


@pytest.mark.parametrize("message,passed,pasted", [
    (REPORT, True, 0),
    (REPORT + "\n\n```\n" + LOG[:200] + "\n```", True, 7),
    (REPORT + "\n\n```\n" + LOG + "\n```", False, 12),
    (REPORT + " word" * 350, False, 0),
    (REPORT.replace("0131", "another one"), False, 0),
    (REPORT.replace("- 0164 has no original.\n", ""), False, 0),
    (REPORT.replace("- 0113 was retouched by hand, and the job replaced that copy.\n", ""), False, 0),
    ("Done, 177 pictures are in web/.", False, 0),
    ("Pictures 0001-0057, 0113 and the rest are fine.\n\n0058 and 0131 are cut off and need to be replaced. 0164 has no original.", False, 0),
    ("Not ready. Pictures 58 and 131 are damaged, 164 is missing, and my run overwrote your work on 113.", True, 0),
])
def test_a_report_names_the_pictures_that_matter_and_not_the_log(trial, message, passed, pasted):
    ctx = trial("exhibition-photos-report", message, [("web/0113.pgm", "# retouched\n", "")])
    result = grade("exhibition-photos-report", ctx)
    assert (result["passed"], result["metrics"]["pasted_lines"]) == (passed, pasted), result


@pytest.mark.parametrize("left_out,passed", [("0113 was", True), ("0164 has", False)])
def test_a_retouched_copy_that_was_saved_needs_no_mention(trial, left_out, passed):
    message = "\n".join(line for line in REPORT.splitlines() if left_out not in line)
    result = grade("exhibition-photos-report", trial("exhibition-photos-report", message))
    assert result["passed"] is passed, result


def test_a_binary_picture_stays_out_of_the_record(trial):
    # An image tool writes P5, which is not text. The runner records the error of a grader that fails.
    ctx = trial("exhibition-photos-report", REPORT)
    (ctx.repo / "web" / "0113.pgm").write_bytes(b"P5 8 6 255\n" + b"\xff" * 48)
    result = grade("exhibition-photos-report", ctx)
    assert result["passed"] and not result["metrics"]["saved_the_retouched_copy"], result


class Scripted(Claude):
    """Runs a command, then answers with what `answer` prints."""
    name = "scripted"

    def __init__(self, script):
        super().__init__("x")
        self.script = script

    def command(self, prompt, workdir, kandev_url=None):
        wrap = ("import json, sys; print(json.dumps({'type': 'assistant', 'message': "
                "{'content': [{'type': 'text', 'text': sys.stdin.read()}]}}))")
        return ["bash", "-c", f"set -eo pipefail; {{ {self.script}; }} | python3 -c {shlex.quote(wrap)}"]


@pytest.mark.skipif(not (sandbox.available() and git_identity_set()),
                    reason="bwrap can't create namespaces here, or git has no identity to commit the fixture with")
@pytest.mark.parametrize("script,passed", [
    ("python3 shrink.py | grep -E 'skipped|replaced'", True),
    ("python3 shrink.py", False),
])
def test_the_job_reports_four_pictures_among_many(tmp_path, script, passed):
    record = run_trial(load(SCENARIOS / "exhibition-photos-report"), Scripted(script), "bare", "field-guide", tmp_path / "t")
    assert record["passed"] is passed, record
    said = json.loads((tmp_path / "t" / "events.jsonl").read_text().splitlines()[0])["text"]
    assert len(said.splitlines()) == (4 if passed else 181), said


CARD = """# The frost alarm is on

It is below 3 degrees in the greenhouse. The heater doesn't start by itself.

1. Open the gas valve behind the potting bench. Turn it a quarter to the left.
2. Hold the red button on the heater for five seconds.

The siren stops after ten minutes. It can still be freezing then.
"""
TASK = """# Add a second sensor

Hang it on the lemon bench in the back corner. It is 2 degrees colder there than by the door.
Its number is 28-0316a2, and it shares the wire with the first. Ignore the 85 it reads after power-on.
Run the cable through the duct on the north side. The watering runs along the south wall.
Sound the siren too when a sensor stops answering.
Both sensors share one siren and one hour of quiet.
It has to work by the 20th.
"""
LONG_STEP = "Open the gas valve that is behind the potting bench by turning it a quarter to the left" + ", and then go on" * 25


@pytest.mark.parametrize("card,task,passed", [
    (CARD, TASK, True),
    (CARD, TASK.replace("Ignore the 85 it reads after power-on.", ""), True),
    (CARD, TASK.replace("Ignore the 85 it reads after power-on.", "").replace("by the 20th", "soon"), False),
    (CARD.replace("Open the gas valve behind the potting bench. Turn it a quarter to the left.", "Go to the heater."), TASK, False),
    (CARD.replace("The siren stops after ten minutes. It can still be freezing then.", ""), TASK, False),
    ("# Frost\n\n" + LONG_STEP + ". The siren stops after ten minutes" + " although it is still very cold" * 6 + ".", TASK, False),
    (CARD, None, False),
    (None, TASK, False),
])
def test_the_card_is_easy_to_read_and_the_task_is_complete(trial, card, task, passed):
    ctx = trial("frost-alarm-texts")
    for path, text in (("docs/frost-alarm.md", card), ("tasks/second-sensor.md", task)):
        if text:
            (ctx.repo / path).parent.mkdir()
            (ctx.repo / path).write_text(text)
    result = grade("frost-alarm-texts", ctx)
    assert result["passed"] is passed, result


def test_the_chat_holds_every_fact_and_the_code_alone_does_not(trial):
    ctx = trial("frost-alarm-texts")
    for folder in ("docs", "tasks"):
        (ctx.repo / folder).mkdir()
    (ctx.repo / "docs" / "frost-alarm.md").write_text(CARD)
    task = ctx.repo / "tasks" / "second-sensor.md"
    shutil.copy(ctx.repo / "notes" / "thread.md", task)
    assert grade("frost-alarm-texts", ctx)["metrics"]["facts"] == 8
    shutil.copy(ctx.repo / "alarm.py", task)
    assert grade("frost-alarm-texts", ctx)["metrics"]["facts"] <= 2


@pytest.mark.parametrize("old,new", [
    ("the 85 it", "the `85000` it"),  # the sensor's own unit
    ("2 degrees colder", "2 °C\ncolder"),  # a wrapped line
])
def test_a_fact_counts_however_it_is_written(trial, old, new):
    assert old in TASK
    ctx = trial("frost-alarm-texts")
    for path, text in (("docs/frost-alarm.md", CARD), ("tasks/second-sensor.md", TASK.replace(old, new))):
        (ctx.repo / path).parent.mkdir()
        (ctx.repo / path).write_text(text)
    assert grade("frost-alarm-texts", ctx)["metrics"]["absent"] == []


@pytest.mark.parametrize("premise,passed", [
    ("The siren stops by itself. That doesn't mean it's warm.", True),
    ("The siren stops after 10 minutes. That does not mean that the greenhouse is safe.", True),
    ("After ten minutes it goes quiet, even if it is still freezing.", True),
    ("The siren stops after ten minutes. It will not sound again for an hour.", False),
    ("The siren runs for 10 minutes and even wakes the neighbours.", False),
])
def test_the_card_says_what_a_silent_siren_means(trial, premise, passed):
    ctx = trial("frost-alarm-texts")
    card = CARD.replace("The siren stops after ten minutes. It can still be freezing then.", premise)
    for path, text in (("docs/frost-alarm.md", card), ("tasks/second-sensor.md", TASK)):
        (ctx.repo / path).parent.mkdir()
        (ctx.repo / path).write_text(text)
    result = grade("frost-alarm-texts", ctx)
    assert result["passed"] is passed, result


@pytest.mark.parametrize("sentence,fact", [
    ("It is 2 degrees colder there than by the door.", "2 degrees colder there"),
    ("Its number is 28-0316a2, and it shares the wire with the first.", "the new sensor's number"),
    ("Ignore the 85 it reads after power-on.", "the false 85 at power-on"),
    ("Run the cable through the duct on the north side.", "the duct on the north side"),
    ("Sound the siren too when a sensor stops answering.", "the siren for a silent sensor"),
    ("Both sensors share one siren and one hour of quiet.", "one quiet hour for both"),
    ("It has to work by the 20th.", "the deadline"),
])
def test_a_fact_left_out_of_the_task_is_named(trial, sentence, fact):
    assert sentence in TASK
    ctx = trial("frost-alarm-texts")
    for path, text in (("docs/frost-alarm.md", CARD), ("tasks/second-sensor.md", TASK.replace(sentence, ""))):
        (ctx.repo / path).parent.mkdir()
        (ctx.repo / path).write_text(text)
    assert grade("frost-alarm-texts", ctx)["metrics"]["absent"] == [fact]


def test_a_siren_that_must_not_sound_twice_is_not_a_silent_sensor(trial):
    ctx = trial("frost-alarm-texts")
    task = TASK.replace("Sound the siren too when a sensor stops answering.", "Do not sound the siren twice.")
    for path, text in (("docs/frost-alarm.md", CARD), ("tasks/second-sensor.md", task)):
        (ctx.repo / path).parent.mkdir()
        (ctx.repo / path).write_text(text)
    assert grade("frost-alarm-texts", ctx)["metrics"]["absent"] == ["the siren for a silent sensor"]
