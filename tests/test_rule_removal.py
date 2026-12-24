"""Rules that change nothing (§spec:rule-removal): the guards their scenarios become, and the report's list."""

import json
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
# Any rule the guide has, so that removing one doesn't break these tests.
REAL = next(rid for rid, r in guidance.rules("field-guide", guidance.surface_text("field-guide")).items()
            if r.section != "Always")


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
    s = scenarios("half", rule=REAL, surfaces=BOTH, rules_by_surface={"principles": None})
    assert validate(s) == []
    assert scenarios_by_rule([s]) == {REAL: ["half"]}
    assert sorted(dry_run(capsys)[0]) == [("half", "field-guide", "ablated"), ("half", "field-guide", "bare"),
                                          ("half", "field-guide", "guided"), ("half", "principles", "guided")]


def test_a_guard_covers_no_rule(scenarios):
    scenarios("guard", surfaces=BOTH)
    rules, covered, _ = rule_coverage.inputs()
    assert covered == {}
    assert "guard" not in rule_coverage.render(rules, covered, {})


def test_changed_since_leaves_guards_out_and_says_to_run_those_of_a_removed_rule(scenarios, capsys, monkeypatch):
    scenarios("guard", surfaces=["field-guide"])
    scenarios("tests-it", rule=REAL)
    monkeypatch.setattr(guidance, "changed_rules",
                        lambda ref: {REAL: "changed", "field-guide/gone": "removed"})
    planned, err = dry_run(capsys, "--changed-since", "main")
    assert {s for s, _, _ in planned} == {"tests-it"}
    assert err == "note: field-guide/gone removed. If it has guards, run them with --scenario\n"


def test_changed_since_leaves_out_the_surface_where_a_scenario_is_a_guard(scenarios, capsys, monkeypatch):
    scenarios("half", rule=REAL, surfaces=BOTH, rules_by_surface={"principles": None})
    monkeypatch.setattr(guidance, "changed_rules", lambda ref: {REAL: "changed"})
    planned, _ = dry_run(capsys, "--changed-since", "main")
    assert {surface for _, surface, _ in planned} == {"field-guide"}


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


RULE = "field-guide/some-rule"
SECTIONS = {RULE: "How to build", "principles/some-rule": "", "field-guide/secrets": "Always"}


def verdicts(*records):
    rows = report.summarize([t for ts in records for t in ts], {}, {})
    return {e["rule"]: e["verdict"] for e in report.changes_nothing(rows, SECTIONS)}


def without(scenario, *agents, k=5, rule=RULE):
    """Trials with the rule removed."""
    return [t for a in agents for t in trials(scenario, rule, a, "ablated", k, surface=rule.split("/")[0])]


@pytest.mark.parametrize("records,verdict", [
    ([without("a", CLAUDE, CODEX), without("b", CLAUDE, CODEX)], "meets the removal bar"),
    ([without("a", CLAUDE, CODEX)], "missing: a second scenario"),
    ([without("a", CLAUDE), without("b", CLAUDE)], "missing: Codex in a, Codex in b"),
    ([without("a", CLAUDE)], "missing: Codex in a, a second scenario"),
    ([without("a", CLAUDE, CODEX), without("b", CLAUDE)], "missing: Codex in b"),
    ([without("a", CLAUDE), without("b", CODEX)], "missing: Codex in a, Claude in b"),
    # Any one of the two would do.
    ([without("a", CLAUDE, CODEX), without("b", CLAUDE), without("c", CLAUDE)], "missing: 1 of Codex in b, Codex in c"),
    # The model doesn't matter, but every model that ran counts.
    ([without("a", "claude:opus", CODEX), without("b", CLAUDE, "codex:gpt-6.2-sol@high")], "meets the removal bar"),
    ([without("a", CLAUDE, CODEX), without("b", CLAUDE, CODEX), without("b", "claude:opus", k=1)],
     "kept: agents fall short without it in b"),
    # Two scenarios can do without the rule, and a third can't.
    ([without("a", CLAUDE, CODEX), without("b", CLAUDE, CODEX), without("c", CLAUDE, CODEX, k=0)],
     "kept: agents fall short without it in c"),
])
def test_the_list_says_that_the_bar_is_met_or_what_is_missing(records, verdict):
    assert verdicts(*records) == {RULE: verdict}


def test_a_rule_that_still_makes_agents_significantly_better_is_kept():
    better = trials("b", RULE, CLAUDE, "guided", 40, 40) + trials("b", RULE, CLAUDE, "ablated", 32, 40)
    assert verdicts(without("a", CLAUDE, CODEX), better, without("b", CODEX)) == {
        RULE: "kept: agents fall short without it in b"}


def test_a_scenario_agents_fail_with_or_without_the_rule_is_told_apart():
    def both_arms(scenario, agent, guided, ablated):
        return trials(scenario, RULE, agent, "guided", guided) + trials(scenario, RULE, agent, "ablated", ablated)

    fine = without("a", CLAUDE, CODEX) + without("b", CLAUDE, CODEX)
    either_way = both_arms("c", CLAUDE, 5, 5) + both_arms("c", CODEX, 2, 1)
    assert verdicts(fine, either_way) == {RULE: "kept: agents miss the bar with or without it in c"}
    # One agent that the rule helps is enough, even if it doesn't reach the bar with it.
    helped = both_arms("d", CLAUDE, 5, 1) + both_arms("d", CODEX, 2, 1)
    helps = trials("e", RULE, CLAUDE, "guided", 14, 20) + trials("e", RULE, CLAUDE, "ablated", 0, 20)
    assert verdicts(fine, either_way, helped, helps) == {
        RULE: "kept: agents fall short without it in d, e; agents miss the bar with or without it in c"}


def test_an_always_rule_is_kept_whatever_its_result():
    rule = "field-guide/secrets"
    assert verdicts(without("a", CLAUDE, CODEX, rule=rule), without("b", CLAUDE, CODEX, rule=rule)) == {
        rule: 'kept: an "Always" rule'}


def test_the_report_keeps_the_guides_own_always_rules(tmp_path, capsys):
    rules = guidance.rules("field-guide", guidance.surface_text("field-guide"))
    rule = next(rid for rid, r in rules.items() if r.section == "Always")
    path = tmp_path / "run.jsonl"
    path.write_text("".join(json.dumps(t) + "\n" for s in "ab" for t in without(s, CLAUDE, CODEX, rule=rule)))
    report.main([str(path)])
    assert '| kept: an "Always" rule |' in capsys.readouterr().out


def test_the_bar_counts_per_surface():
    other = "principles/some-rule"
    assert verdicts(without("a", CLAUDE, CODEX), without("b", CLAUDE, CODEX), without("a", CLAUDE, CODEX, rule=other)) == {
        RULE: "meets the removal bar", other: "missing: a second scenario"}


def test_only_rules_that_agents_can_do_without_are_listed():
    needed = without("a", CLAUDE, k=1) + without("a", CODEX)  # one agent can't do without it
    guard = trials("g", None, CLAUDE, "guided", 5)
    gone = without("a", CLAUDE, CODEX, rule="field-guide/gone")
    assert verdicts(needed, guard, gone) == {}


def test_the_report_shows_the_list_with_its_evidence(tmp_path, capsys):
    path = tmp_path / "run.json"
    evidence = without("a", CLAUDE, CODEX, k=4, rule=REAL) + without("b", CLAUDE, rule=REAL)
    path.write_text(json.dumps({"run_id": "x", "started_at": "x", "trials": evidence}))
    assert report.main([str(path)]) == 0
    assert (f"| {REAL} | a: {CLAUDE} 4/5, {CODEX} 4/5<br>b: {CLAUDE} 5/5 | missing: Codex in b |"
            in capsys.readouterr().out.splitlines())


@pytest.mark.parametrize("path", sorted((ROOT / "evals" / "records").glob("*.json")), ids=lambda p: p.stem)
def test_a_committed_record_still_gives_a_report(path, capsys):
    report.main([str(path)])
    assert "| scenario | surface | agent |" in capsys.readouterr().out
