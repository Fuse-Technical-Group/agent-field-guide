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


def test_a_new_rule_shows_up_as_to_do():
    more = {**RULES, "field-guide": guidance.all_rules("field-guide", GUIDE + "- **New rule.** Do it.\n")}
    assert "| New rule | to do | |" in rule_coverage.render(more, COVERED, REASONS)
