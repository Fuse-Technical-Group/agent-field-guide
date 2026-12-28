"""Kandev board steps as a surface of the evals (§spec:board-step-evals): IDs and the scenarios that name them."""

import json
import sys
import textwrap

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

import report  # noqa: E402
import run  # noqa: E402
from afg_evals import guidance  # noqa: E402
from afg_evals.scenario import Scenario, validate  # noqa: E402

STEP = "workflows/mill/grind"
PROMPT = textwrap.dedent("""\
    GRIND the batch. Don't stop early.

    GROUND RULES:
    - Remote: fetch only.
    - Principles — injected below:
    @principles

    1. Read the plan.
    2. For each sack in order:
       - Weigh it first.
       - Checks per sack: before the next sack, run its checks.

         Note the result.
       - Write its handoff from the template (design:design-handoff) and file it: no copies.
       READ-BACK: compare the weights.
    4b. SACK RECORDS — keep them.
    5. SIGNAL: when all is done, call the tool.

    Batch scope:
    {{task_prompt}}
    """)


def ids(prompt):
    return [r.id.removeprefix(f"{STEP}/") for r in guidance.all_rules(STEP, prompt) if r.id]


def move(prompt, line, before, indent=""):
    """The prompt with one line moved in front of another, at another depth."""
    lines = prompt.split("\n")
    found = next(x for x in lines if line in x)
    lines.remove(found)
    lines.insert(next(i for i, x in enumerate(lines) if before in x), indent + found.strip())
    return "\n".join(lines)


def test_each_labelled_instruction_of_a_step_has_an_id_nested_ones_included():
    assert ids(PROMPT) == ["remote", "principles", "for-each-sack-in-order", "checks-per-sack",
                           "read-back", "sack-records", "signal"]


def test_an_instruction_without_a_label_is_listed_by_its_opening_words():
    assert [r.title for r in guidance.all_rules(STEP, PROMPT) if not r.id] == [
        "GRIND the batch…", "GROUND RULES…", "@principles…", "Read the plan…", "Weigh it first…",
        "Note the result…", "Write its handoff from the template…", "Batch scope…", "{{task_prompt}}…"]


@pytest.mark.parametrize("line, label", [
    ("- One two three four five six seven eight: go.", ["one-two-three-four-five-six-seven-eight"]),
    ("- One two three four five six seven eight nine: go.", []),
    ("- Copy it to host:path and stop.", []),
    ("- SIGNAL — the last action: call it.", ["signal"]),
    ('- Tasks on "AFG - Review": leave them.', ["tasks-on-afg-review"]),
    ("- READ-ONLY. No edits.", []),
])
def test_a_label_is_the_phrase_before_the_first_colon_or_dash_of_at_most_eight_words(line, label):
    assert ids(line) == label


def test_an_id_stays_when_its_instruction_moves():
    for moved in (move(PROMPT, "Checks per sack", "GROUND RULES"),
                  move(PROMPT, "SACK RECORDS", "Weigh it first", "   "),
                  move(PROMPT, "SIGNAL", "1. Read")):
        assert moved != PROMPT
        assert sorted(ids(moved)) == sorted(ids(PROMPT))


def test_the_steps_are_read_from_the_boards_in_src():
    steps = guidance.documents("workflows")
    assert "workflows/batches/verify-harden" in steps
    assert {s.split("/")[1] for s in steps} == {p.stem for p in (ROOT / "src/kandev/workflows").glob("*.yml")}
    assert "workflows/batches/verify-harden/signal" in {r.id for r in guidance.surface_rules("workflows")}


def test_the_steps_can_be_read_at_a_ref():
    assert "SIGNAL" in guidance.documents("workflows", "HEAD")["workflows/batches/verify-harden"]
    assert guidance.documents("workflows", "no-such-ref") == {}


def naming(tmp_path, rule):
    (tmp_path / "grade.py").touch()
    return Scenario(id="sacks", rule=rule, prompt="Grind.", dir=tmp_path, surfaces=["workflows"],
                    board={"task": {"id": "5e0f3a61-8c1f-4d0e-9a52-6b1f0c7d2e94", "title": "Grind the sacks"}})


def test_a_scenario_names_one_instruction_of_one_step(tmp_path, monkeypatch):
    twice = PROMPT + "- Signal: again.\n"
    monkeypatch.setattr(guidance, "documents", lambda surface, ref=None: {STEP: PROMPT, "workflows/mill/pack": twice})
    assert validate(naming(tmp_path, f"{STEP}/signal")) == []
    assert validate(naming(tmp_path, f"{STEP}/gone")) == [f"sacks: rule {STEP}/gone not found on surface workflows"]
    assert validate(naming(tmp_path, "workflows/mill/pack/signal")) == [
        "sacks: 2 rules on surface workflows have the ID workflows/mill/pack/signal. Give each its own label"]


def test_the_report_judges_a_board_instruction_like_any_rule(tmp_path, capsys):
    rule = "workflows/batches/verify-harden/signal"
    trials = [{"scenario": "a", "rule": rule, "surface": "workflows", "agent": "claude:sonnet", "arm": arm,
               "passed": True, "duration_s": 1} for arm in ("guided", "ablated") for _ in range(5)]
    path = tmp_path / "run.json"
    path.write_text(json.dumps({"run_id": "x", "started_at": "x", "trials": trials}))
    report.main([str(path)])
    assert f"| {rule} | a: claude:sonnet 5/5 | missing: Codex in a, a second scenario |" in capsys.readouterr().out


def taken_out(rid):
    """The lines that ablation removes from PROMPT, after checking that it changes nothing else."""
    rule = guidance.rules(STEP, PROMPT)[f"{STEP}/{rid}"]
    before = PROMPT.split("\n")
    assert guidance.ablate(STEP, PROMPT, rule.id).split("\n") == before[:rule.start] + before[rule.end:]
    return [line.strip() for line in before[rule.start:rule.end]]


def test_ablation_takes_an_instruction_with_everything_nested_under_it():
    assert taken_out("signal") == ["5. SIGNAL: when all is done, call the tool."]
    assert taken_out("checks-per-sack") == [
        "- Checks per sack: before the next sack, run its checks.", "", "Note the result."]
    whole = taken_out("for-each-sack-in-order")
    assert (whole[0], whole[-1]) == ("2. For each sack in order:", "READ-BACK: compare the weights.")
    # The reference on the next line isn't indented under it, so the shared prompt stays.
    assert taken_out("principles") == ["- Principles — injected below:"]


def test_ablating_the_done_signal_of_a_real_step_takes_out_that_item_only():
    step = "workflows/batches/verify-harden"
    prompt = guidance.surface_text(step)
    gone = set(prompt.split("\n")) - set(guidance.ablate(step, prompt, f"{step}/signal").split("\n"))
    assert len(gone) == 1 and "SIGNAL —" in gone.pop()


def changes(new, old=PROMPT):
    """What changed, by its name inside the step."""
    found = guidance.changes({STEP: old}, {STEP: new})
    return {k.removeprefix(STEP).lstrip("/, "): how for k, how in found.items()}


def test_a_change_is_reported_by_the_innermost_instruction():
    assert changes(PROMPT.replace("run its checks", "run all checks")) == {"checks-per-sack": "changed"}
    assert changes(PROMPT.replace("compare the weights", "note the weights")) == {"read-back": "changed"}
    assert changes(PROMPT.replace("sack in order:", "sack in order: twice")) == {"for-each-sack-in-order": "changed"}
    assert changes(PROMPT) == {}


def test_a_change_to_unlabelled_text_is_reported_by_its_opening_words():
    assert changes(PROMPT.replace("Don't stop early", "Stop early")) == {'"GRIND the batch…"': "changed"}
    assert changes(PROMPT.replace("Weigh it first", "Weigh it last")) == {
        '"Weigh it first…"': "removed", '"Weigh it last…"': "added"}
    assert changes(PROMPT.replace("@principles\n", "")) == {'"@principles…"': "removed"}


def test_an_instruction_that_comes_or_goes_does_not_report_the_renumbered_ones():
    assert changes(PROMPT.replace("1. Read the plan.\n2. ", "1. ").replace("5. SIGNAL", "4. SIGNAL")) == {
        '"Read the plan…"': "removed"}
    assert changes(PROMPT.replace("5. SIGNAL", "5. SWEEP: clean up.\n6. SIGNAL")) == {"sweep": "added"}


def test_one_of_two_instructions_with_the_same_label_can_change():
    twice = PROMPT + "- Signal: again.\n"
    assert changes(twice) == {"signal": "changed"}
    assert changes(twice.replace("again", "once more"), old=twice) == {"signal": "changed"}


def test_instructions_that_only_change_places_are_reported_as_their_step():
    assert changes(move(PROMPT, "SACK RECORDS", "1. Read")) == {"": "reordered"}
    # Into the nested list, with its neighbours the same.
    assert changes(PROMPT.replace("4b. SACK", "   4b. SACK")) == {"": "reordered"}


def test_steps_and_boards_that_are_new_or_gone_report_their_instructions():
    old = {"workflows/mill/pack": "- Tie: twice.", "workflows/barn/stack": "Stack it."}
    new = {"workflows/mill/weigh": "- Tie: twice.\nRest."}
    assert guidance.changes(old, new) == {
        "workflows/mill/pack/tie": "removed", 'workflows/barn/stack, "Stack it…"': "removed",
        "workflows/mill/weigh/tie": "added", 'workflows/mill/weigh, "Rest…"': "added"}


def test_changed_since_says_what_changed_in_the_steps(monkeypatch, capsys):
    monkeypatch.setattr(guidance, "changed_rules", lambda ref: {
        f"{STEP}/signal": "changed", f'{STEP}, "Weigh it…"': "added", f'{STEP}, "Rest…"': "removed",
        STEP: "reordered", "field-guide/no-such-rule": "changed"})

    def notes(*args):
        assert run.main(["--agent", "claude:sonnet", "--dry-run", "--changed-since", "main", *args]) == 0
        return capsys.readouterr().err.splitlines()

    board = [f"note: {STEP}: its instructions changed places",
             f'note: {STEP}, "Rest…" removed',
             f'note: {STEP}, "Weigh it…" added but it has no label, so no scenario covers it',
             f"note: {STEP}/signal changed but no scenario covers it"]
    assert notes("--surface", "workflows") == [*board, "nothing to run"]
    assert notes() == ["note: field-guide/no-such-rule changed but no scenario covers it", *board, "nothing to run"]


def test_the_checks_rule_of_the_batches_board_can_be_named():
    rid = "workflows/batches/implement/checks-per-workstream"
    assert [r.id for r in guidance.surface_rules("workflows")].count(rid) == 1
