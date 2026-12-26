"""evals/rule_coverage.py: the committed page is current, its reasons hold, and each state shows as described."""

import sys

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

import rule_coverage  # noqa: E402
from afg_evals import guidance  # noqa: E402

GUIDE = """\
## Always

- **Secrets.** Never commit them.
- **Licenses.** Check them.

## Delivery

- Work on a branch. Open a pull request.
"""
PRINCIPLES = "1. FIRST RULE — do one thing.\n"
RULES = {
    "field-guide": guidance.all_rules("field-guide", GUIDE),
    "principles": guidance.all_rules("principles", PRINCIPLES),
}
COVERED = {"field-guide/secrets": ["b-scenario", "a-scenario"]}
REASONS = {"field-guide/licenses": {"reason": "No task shows it.", "testable_when": "A fixture has a license."}}


def test_the_page_is_up_to_date():
    assert rule_coverage.PAGE.read_text() == rule_coverage.current_page(), (
        "evals/COVERAGE.md is out of date. Run `uv run evals/rule_coverage.py` and commit it.")


def test_every_reason_names_a_rule_that_exists_and_has_no_scenario():
    assert rule_coverage.problems(*rule_coverage.inputs()) == []


def test_every_rule_has_an_eval_or_a_reason_or_is_an_older_one_on_the_to_do_list():
    found = rule_coverage.gate(*rule_coverage.inputs(), rule_coverage.to_do_list())
    assert not found, "\n" + "\n".join(found)


def test_a_reason_for_a_rule_that_does_not_exist_is_a_problem():
    reasons = {"field-guide/gone": REASONS["field-guide/licenses"]}
    assert rule_coverage.problems(RULES, COVERED, reasons) == ["field-guide/gone: has a reason, but no such rule exists"]


def test_a_rule_with_a_reason_and_a_scenario_is_a_problem():
    reasons = {"field-guide/secrets": REASONS["field-guide/licenses"]}
    assert rule_coverage.problems(RULES, COVERED, reasons) == [
        "field-guide/secrets: has a reason and a scenario (a-scenario, b-scenario). Remove the reason"]


def test_a_reason_must_say_what_would_make_the_rule_testable():
    reasons = {"field-guide/licenses": {"reason": "No task shows it."}}
    assert rule_coverage.problems(RULES, COVERED, reasons) == ["field-guide/licenses: needs both reason and testable_when"]


def test_the_page_gives_each_rule_one_state():
    page = rule_coverage.render(RULES, COVERED, REASONS)
    rows = [line for line in page.splitlines() if line.startswith("| ")]
    assert "| Secrets | covered | [a-scenario](scenarios/a-scenario/), [b-scenario](scenarios/b-scenario/) |" in rows
    assert "| Licenses | not testable for now | No task shows it. Testable when: A fixture has a license. |" in rows
    assert "| Work on a branch… | to do | |" in rows
    assert "| FIRST RULE | to do | |" in rows
    assert "| [Field guide](#field-guide) | 3 | 1 | 1 | 1 |" in rows
    assert "| [Principles](#principles) | 1 | 0 | 0 | 1 |" in rows


def test_the_page_lists_a_board_instruction_once_it_has_an_eval():
    page = rule_coverage.render(RULES, COVERED, REASONS)
    assert "listed here only once it has an\neval. None has one yet." in page
    signal = "workflows/batches/implement/signal"
    covered = {**COVERED, signal: ["late", "early"]}
    with_one = rule_coverage.render(RULES, covered, REASONS)
    assert f"| {signal} | [early](scenarios/early/), [late](scenarios/late/) |" in with_one.splitlines()
    assert "listed here only once it has an\neval." in with_one and "None has one yet" not in with_one
    # The counts and the gate are about the field guide and the principles.
    assert with_one.split("## Board steps")[0] == page.split("## Board steps")[0]
    assert rule_coverage.gate(LABELLED, covered, REASONS, WAITING_LABELLED) == []


def test_the_rules_that_need_an_eval_leave_board_steps_out():
    assert list(rule_coverage.inputs()[0]) == ["field-guide", "principles"]


def test_a_new_rule_shows_up_as_to_do():
    more = {**RULES, "field-guide": guidance.all_rules("field-guide", GUIDE + "- **New rule.** Do it.\n")}
    assert "| New rule | to do | |" in rule_coverage.render(more, COVERED, REASONS)


# The rules of RULES that are to do, apart from the unlabelled one.
WAITING = ["principles/first-rule"]
LABELLED = {**RULES, "field-guide": guidance.all_rules("field-guide", GUIDE.replace(
    "Work on a branch.", "**Work on a branch.**"))}
WAITING_LABELLED = ["field-guide/work-on-a-branch", *WAITING]


def test_a_rule_to_do_passes_only_on_the_to_do_list():
    assert rule_coverage.gate(LABELLED, COVERED, REASONS, WAITING_LABELLED) == []
    assert rule_coverage.gate(LABELLED, COVERED, REASONS, WAITING) == [
        "field-guide/work-on-a-branch: has no eval. Add a scenario, or a reason in not-testable.yaml"]


def test_a_rule_without_a_label_is_asked_for_one():
    assert rule_coverage.gate(RULES, COVERED, REASONS, WAITING) == [
        'field-guide, "Work on a branch…" under "Delivery": has no label. Set its opening words in bold, '
        "then add a scenario, or a reason in not-testable.yaml"]


def test_two_rules_with_one_label_are_told_apart():
    twice = {**LABELLED, "field-guide": guidance.all_rules("field-guide", GUIDE.replace(
        "Work on a branch.", "**Work on a branch.**") + "- **Secrets!** Rotate them.\n")}
    assert rule_coverage.gate(twice, COVERED, REASONS, WAITING_LABELLED) == [
        'field-guide/secrets: 2 rules have this ID ("Secrets", "Secrets!"). Give each its own label']


def test_a_listed_rule_that_is_gone_or_no_longer_to_do_comes_off_the_list():
    listed = [*WAITING_LABELLED, "field-guide/gone", "field-guide/secrets", "field-guide/licenses"]
    assert rule_coverage.gate(LABELLED, COVERED, REASONS, listed) == [
        "field-guide/gone: is on the to-do list, but no such rule exists. Take it off to-do.yaml",
        "field-guide/secrets: is on the to-do list, but has a scenario (a-scenario, b-scenario). "
        "Take it off to-do.yaml",
        "field-guide/licenses: is on the to-do list, but has a reason. Take it off to-do.yaml"]


def test_the_command_writes_the_page_and_still_fails_on_a_rule_without_an_eval(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(rule_coverage, "PAGE", tmp_path / "COVERAGE.md")
    monkeypatch.setattr(rule_coverage, "TO_DO_LIST", tmp_path / "to-do.yaml")
    monkeypatch.setattr(rule_coverage, "inputs", lambda: (LABELLED, COVERED, REASONS))
    rule_coverage.TO_DO_LIST.write_text("# Only the comment is left.\n")
    assert rule_coverage.main() == 1
    assert "| Work on a branch | to do | |" in rule_coverage.PAGE.read_text()
    assert "field-guide/work-on-a-branch: has no eval" in capsys.readouterr().err
    rule_coverage.TO_DO_LIST.write_text("".join(f"- {rid}\n" for rid in WAITING_LABELLED))
    assert rule_coverage.main() == 0
