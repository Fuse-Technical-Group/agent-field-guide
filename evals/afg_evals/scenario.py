"""Scenarios: a fixture repo, a task prompt, and a grader for one rule.

A scenario that names no rule on a surface is a guard there: it checks that
the behavior still holds with the guidance as it is.
"""

from __future__ import annotations

import importlib.util
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import guidance, standins

SCENARIOS = Path(__file__).resolve().parents[1] / "scenarios"


@dataclass
class Scenario:
    id: str
    rule: str | None  # its ID, e.g. field-guide/clean-up-scratch or workflows/batches/verify-harden/signal; None for a guard
    prompt: str
    dir: Path
    surfaces: list[str] = field(default_factory=list)
    rules_by_surface: dict[str, str | None] = field(default_factory=dict)
    timeout: int = 900
    min_pass: float = 0.8
    hide_kvm: bool = False
    commands: list[str] = field(default_factory=list)  # stand-ins the agent finds before the real ones
    remote: str | None = None  # owner/name on GitHub of the origin that stands in the trial
    step: str | None = None  # the board step a guard runs on, e.g. workflows/batches/implement
    board: dict = field(default_factory=dict)  # kandev.yaml: the task, its plan and its related tasks

    @property
    def fixture(self) -> Path:
        return self.dir / "fixture"

    @property
    def home(self) -> Path | None:
        """Files that the agent finds in its home directory."""
        p = self.dir / "home"
        return p if p.is_dir() else None

    @property
    def setup(self) -> Path | None:
        p = self.dir / "setup.sh"
        return p if p.exists() else None

    @property
    def history(self) -> Path | None:
        """Makes the branches and commits that the remote has besides main."""
        p = self.dir / "history.sh"
        return p if p.exists() else None

    @property
    def board_step(self) -> str | None:
        """The board step the agent works in: the one its rule belongs to."""
        rule = rule_for_surface(self, "workflows")
        return rule.rsplit("/", 1)[0] if rule else self.step

    def grade(self, ctx) -> dict:
        spec = importlib.util.spec_from_file_location(f"grade_{self.id}", self.dir / "grade.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.grade(ctx)


def load(path: Path) -> Scenario:
    data = yaml.safe_load((path / "scenario.yaml").read_text())
    rule = data.get("rule")
    surfaces = data.get("surfaces") or ([rule.split("/", 1)[0]] if rule else [])
    sandbox = data.get("sandbox") or {}
    board = path / "kandev.yaml"
    return Scenario(
        id=data["id"], rule=rule, prompt=data["prompt"].strip(), dir=path,
        surfaces=surfaces, rules_by_surface=data.get("rules_by_surface") or {},
        timeout=int(data.get("timeout", 900)),
        min_pass=float(data.get("min_pass", 0.8)),
        hide_kvm=bool(sandbox.get("hide_kvm", False)),
        commands=data.get("commands") or [], remote=data.get("remote"),
        step=data.get("step"), board=yaml.safe_load(board.read_text()) if board.exists() else {},
    )


def load_all() -> list[Scenario]:
    return [load(p) for p in sorted(SCENARIOS.iterdir()) if (p / "scenario.yaml").exists()]


def rule_for_surface(scenario: Scenario, surface: str) -> str | None:
    """The scenario's rule ID on `surface`, or None where it is a guard.

    A scenario names its rule on one surface; when it also runs on another
    surface, the rule there is found by `rules_by_surface` in scenario.yaml,
    or by the same slug. A null there makes it a guard on that surface only.
    """
    if surface in scenario.rules_by_surface:
        return scenario.rules_by_surface[surface]
    return f"{surface}/{scenario.rule.split('/', 1)[1]}" if scenario.rule else None


def scenarios_by_rule(scenarios: list[Scenario]) -> dict[str, list[str]]:
    """The scenario IDs that test each rule, by rule ID."""
    covered: dict[str, list[str]] = {}
    for s in scenarios:
        for surface in s.surfaces:
            if rid := rule_for_surface(s, surface):
                covered.setdefault(rid, []).append(s.id)
    return covered


def validate(scenario: Scenario) -> list[str]:
    errors = []
    if not scenario.surfaces:
        errors.append(f"{scenario.id}: names no rule, so it is a guard and needs surfaces")
    for s in scenario.surfaces:
        if s not in guidance.SURFACES:
            errors.append(f"{scenario.id}: unknown surface {s}")
            continue
        rid = rule_for_surface(scenario, s)
        named = sum(r.id == rid for r in guidance.surface_rules(s)) if rid else 1
        if not named:
            errors.append(f"{scenario.id}: rule {rid} not found on surface {s}")
        elif named > 1:
            errors.append(f"{scenario.id}: {named} rules on surface {s} have the ID {rid}. Give each its own label")
    if "workflows" in scenario.surfaces:
        task = scenario.board.get("task") or {}
        if not (task.get("id") and task.get("title")):
            errors.append(f"{scenario.id}: a board step needs kandev.yaml with the task's id and title")
        if not scenario.board_step:
            errors.append(f"{scenario.id}: names no rule, so it needs the step it runs on, such as workflows/batches/implement")
        elif not rule_for_surface(scenario, "workflows") and scenario.step not in guidance.board_steps():
            errors.append(f"{scenario.id}: no board step {scenario.step}")
    if missing := sorted(set(scenario.commands) - set(standins.available())):
        errors.append(f"{scenario.id}: no stand-in for {', '.join(missing)} in afg_evals/fixtures/commands")
    if "gh" in scenario.commands and not scenario.remote:
        errors.append(f"{scenario.id}: gh needs a remote")
    if not (scenario.dir / "grade.py").exists():
        errors.append(f"{scenario.id}: missing grade.py")
    return errors
