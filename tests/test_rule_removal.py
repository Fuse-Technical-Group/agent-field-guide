"""Rules that change nothing (§spec:rule-removal): the guards their scenarios become, and the report's list."""

import sys

import pytest
import yaml

from conftest import ROOT

sys.path.insert(0, str(ROOT / "evals"))

import report  # noqa: E402
import rule_coverage  # noqa: E402
import run  # noqa: E402
from afg_evals import guidance, scenario  # noqa: E402
from afg_evals.scenario import load, scenarios_by_rule, validate  # noqa: E402

BOTH = ["field-guide", "principles"]
FAST = "fast-feedback-at-equal-quality"


@pytest.fixture
def scenarios(tmp_path, monkeypatch):
    """Adds scenarios to a directory that stands in for evals/scenarios."""
    monkeypatch.setattr(scenario, "SCENARIOS", tmp_path)

    def add(id, **data):
        (tmp_path / id).mkdir()
        (tmp_path / id / "grade.py").touch()
        (tmp_path / id / "scenario.yaml").write_text(yaml.safe_dump({"id": id, "prompt": "Do it.", **data}))
        return load(tmp_path / id)

    return add


def dry_run(capsys, *args):
    """The (scenario, surface, arm) of each planned trial, and what went to stderr."""
    assert run.main(["--agent", "claude:sonnet", "--trials", "1", "--dry-run", *args]) == 0
    out = capsys.readouterr()
    return [(s, surface, arm) for s, _, surface, arm, _ in map(str.split, out.out.splitlines())], out.err


def test_a_scenario_that_names_a_removed_rule_is_an_error_until_it_becomes_a_guard(scenarios):
    left = scenarios("left", rule="field-guide/removed")
    assert validate(left) == ["left: rule field-guide/removed not found on surface field-guide"]
    assert validate(scenarios("guard", surfaces=["field-guide"])) == []


def test_a_guard_must_say_which_surfaces_it_runs_on(scenarios):
    assert validate(scenarios("guard")) == ["guard: names no rule, so it is a guard and needs surfaces"]


def test_a_guard_runs_the_full_guidance_only(scenarios, capsys):
    scenarios("guard", surfaces=BOTH)
    assert dry_run(capsys)[0] == [("guard", "field-guide", "guided"), ("guard", "principles", "guided")]
    assert dry_run(capsys, "--arm", "ablated")[0] == []


def test_a_rule_can_leave_one_surface_and_stay_on_the_other(scenarios, capsys):
    s = scenarios("half", rule=f"field-guide/{FAST}", surfaces=BOTH, rules_by_surface={"principles": None})
    assert validate(s) == []
    assert scenarios_by_rule([s]) == {f"field-guide/{FAST}": ["half"]}
    assert sorted(dry_run(capsys)[0]) == [("half", "field-guide", "ablated"), ("half", "field-guide", "bare"),
                                          ("half", "field-guide", "guided"), ("half", "principles", "guided")]


def test_a_guard_covers_no_rule(scenarios):
    scenarios("guard", surfaces=BOTH)
    rules, covered, _ = rule_coverage.inputs()
    assert covered == {}
    assert "guard" not in rule_coverage.render(rules, covered, {})


def test_changed_since_leaves_guards_out_and_says_to_run_those_of_a_removed_rule(scenarios, capsys, monkeypatch):
    scenarios("guard", surfaces=["field-guide"])
    scenarios("tests-it", rule="field-guide/secrets")
    monkeypatch.setattr(guidance, "changed_rules",
                        lambda ref: {"field-guide/secrets": "changed", "field-guide/gone": "removed"})
    planned, err = dry_run(capsys, "--changed-since", "main")
    assert {s for s, _, _ in planned} == {"tests-it"}
    assert err == "note: field-guide/gone removed. Run its guards with --scenario\n"


CLAUDE, CODEX = "claude:sonnet", "codex:gpt-6.2-sol"


def trials(scenario, rule, agent, arm, k, n=5, surface="field-guide"):
    return [{"scenario": scenario, "rule": rule, "surface": surface, "agent": agent, "arm": arm, "passed": i < k}
            for i in range(n)]


def test_the_report_flags_a_guard_below_the_bar_or_its_baseline():
    # The baseline has no rule in its key, so it outlives the rule.
    baselines = {f"g|field-guide|{CLAUDE}": {"k": 20, "n": 20}}
    [row] = report.summarize(trials("g", None, CLAUDE, "guided", 3), baselines, {})
    assert row["signals"] == ["below-bar", "regression"]
    [row] = report.summarize(trials("g", None, CLAUDE, "guided", 5), baselines, {})
    assert row["signals"] == []


def test_records_from_before_and_after_a_scenario_became_a_guard_load_together():
    before = trials("g", "field-guide/gone", CLAUDE, "guided", 5) + trials("g", "field-guide/gone", CLAUDE, "ablated", 5)
    used = report.latest([before, trials("g", None, CLAUDE, "guided", 2)])
    guard, old = report.summarize(used, {}, {})
    assert (guard["rule"], guard["signals"]) == (None, ["below-bar"])
    assert (old["rule"], list(old["arms"])) == ("field-guide/gone", ["ablated"])
