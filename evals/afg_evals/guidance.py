"""Guidance surfaces, and rules addressed by stable IDs.

A surface is one way guidance reaches an agent. A rule is one item of a
surface: a bold-labelled bullet of the field guide, or a numbered principle.
Rule IDs come from labels and titles, never numbers, so renumbering does not
break a scenario.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SURFACES = {
    # The starter AGENTS.md a repo installs: the field guide as agents see it.
    "field-guide": "dist/agents-md/AGENTS.md",
    # The shared prompt the Kandev boards inject into step prompts.
    "principles": "src/prompts/principles.md",
}

_BULLET = re.compile(r"^- \*\*(?P<label>[^*]+?)\.?\*\*")
_PRINCIPLE = re.compile(r"^\d+\. (?P<title>[^—]+?) —")
_NEXT_PRINCIPLE = re.compile(r"^\d+\. ")


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


@dataclass(frozen=True)
class Rule:
    id: str
    start: int  # first line index
    end: int  # one past the last line index


def surface_text(surface: str, ref: str | None = None) -> str:
    path = SURFACES[surface]
    if ref is None:
        return (ROOT / path).read_text()
    out = subprocess.run(
        ["git", "-C", str(ROOT), "show", f"{ref}:{path}"],
        capture_output=True, text=True,
    )
    return out.stdout if out.returncode == 0 else ""


def rules(surface: str, text: str) -> dict[str, Rule]:
    lines = text.split("\n")
    found: dict[str, Rule] = {}
    i = 0
    while i < len(lines):
        if surface == "field-guide" and (m := _BULLET.match(lines[i])):
            j = i + 1
            while j < len(lines) and lines[j].startswith("  "):
                j += 1
            rid = f"{surface}/{slug(m['label'])}"
        elif surface == "principles" and (m := _PRINCIPLE.match(lines[i])):
            j = i + 1
            while j < len(lines) and not _NEXT_PRINCIPLE.match(lines[j]):
                j += 1
            while j > i + 1 and not lines[j - 1].strip():
                j -= 1
            rid = f"{surface}/{slug(m['title'])}"
        else:
            i += 1
            continue
        found[rid] = Rule(rid, i, j)
        i = j
    return found


def rule_text(surface: str, text: str, rule_id: str) -> str:
    r = rules(surface, text)[rule_id]
    return "\n".join(text.split("\n")[r.start:r.end])


def ablate(surface: str, text: str, rule_id: str) -> str:
    """The surface with one rule removed and everything else unchanged."""
    r = rules(surface, text)[rule_id]
    lines = text.split("\n")
    return "\n".join(lines[:r.start] + lines[r.end:])


def changed_rules(ref: str) -> dict[str, str]:
    """Rule IDs whose text differs between `ref` and the working tree.

    Maps each to "changed", "added" or "removed".
    """
    out: dict[str, str] = {}
    for surface in SURFACES:
        old_text, new_text = surface_text(surface, ref), surface_text(surface)
        old_ids = {k: rule_text(surface, old_text, k) for k in rules(surface, old_text)}
        new_ids = {k: rule_text(surface, new_text, k) for k in rules(surface, new_text)}
        for k in new_ids.keys() - old_ids.keys():
            out[k] = "added"
        for k in old_ids.keys() - new_ids.keys():
            out[k] = "removed"
        for k in new_ids.keys() & old_ids.keys():
            if new_ids[k] != old_ids[k]:
                out[k] = "changed"
    return out
