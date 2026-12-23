"""Scenarios: a fixture repo, a task prompt, and a grader for one rule."""

from __future__ import annotations

import importlib.util
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import guidance

SCENARIOS = Path(__file__).resolve().parents[1] / "scenarios"


@dataclass
class Scenario:
    id: str
    rule: str  # surface/rule-slug, e.g. field-guide/clean-up-scratch
    prompt: str
    dir: Path
    surfaces: list[str] = field(default_factory=list)
    timeout: int = 900
    min_pass: float = 0.8
    hide_kvm: bool = False

    @property
    def fixture(self) -> Path:
        return self.dir / "fixture"

    @property
    def setup(self) -> Path | None:
        p = self.dir / "setup.sh"
        return p if p.exists() else None

    def grade(self, ctx) -> dict:
        spec = importlib.util.spec_from_file_location(f"grade_{self.id}", self.dir / "grade.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.grade(ctx)


def load(path: Path) -> Scenario:
    data = yaml.safe_load((path / "scenario.yaml").read_text())
    surfaces = data.get("surfaces") or [data["rule"].split("/", 1)[0]]
    sandbox = data.get("sandbox") or {}
    return Scenario(
        id=data["id"], rule=data["rule"], prompt=data["prompt"].strip(), dir=path,
        surfaces=surfaces, timeout=int(data.get("timeout", 900)),
        min_pass=float(data.get("min_pass", 0.8)),
        hide_kvm=bool(sandbox.get("hide_kvm", False)),
    )


def load_all() -> list[Scenario]:
    return [load(p) for p in sorted(SCENARIOS.iterdir()) if (p / "scenario.yaml").exists()]


def rule_for_surface(scenario: Scenario, surface: str) -> str:
    """The scenario's rule ID on `surface`.

    A scenario names its rule on one surface; when it also runs on another
    surface, the rule there is found by `rules_by_surface` in scenario.yaml,
    or by the same slug.
    """
    own_surface, slug = scenario.rule.split("/", 1)
    if surface == own_surface:
        return scenario.rule
    data = yaml.safe_load((scenario.dir / "scenario.yaml").read_text())
    return (data.get("rules_by_surface") or {}).get(surface, f"{surface}/{slug}")


def scenarios_by_rule(scenarios: list[Scenario]) -> dict[str, list[str]]:
    """The scenario IDs that test each rule, by rule ID."""
    covered: dict[str, list[str]] = {}
    for s in scenarios:
        for surface in s.surfaces:
            covered.setdefault(rule_for_surface(s, surface), []).append(s.id)
    return covered


def validate(scenario: Scenario) -> list[str]:
    errors = []
    for s in scenario.surfaces:
        if s not in guidance.SURFACES:
            errors.append(f"{scenario.id}: unknown surface {s}")
            continue
        rid = rule_for_surface(scenario, s)
        if rid not in guidance.rules(s, guidance.surface_text(s)):
            errors.append(f"{scenario.id}: rule {rid} not found on surface {s}")
    if not (scenario.dir / "grade.py").exists():
        errors.append(f"{scenario.id}: missing grade.py")
    return errors
