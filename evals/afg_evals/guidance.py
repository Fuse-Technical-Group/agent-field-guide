"""Guidance surfaces, and rules addressed by stable IDs.

A surface is one way guidance reaches an agent. A rule is one item of a
surface: a bullet of the field guide, a numbered principle, or an instruction
in a step of a Kandev board. Rule IDs come from labels and titles, never
numbers, so renumbering does not break a scenario. A rule without a label has
no ID until it gets one.

The field guide and the principles are one text each. Each board step is a text
of its own, named by the start of its rules' IDs, such as
workflows/batches/implement. The functions that take a text take that name too.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]

SURFACES = {
    # The starter AGENTS.md a repo installs: the field guide as agents see it.
    "field-guide": "dist/agents-md/AGENTS.md",
    # The shared prompt the Kandev boards inject into step prompts.
    "principles": "src/prompts/principles.md",
    # The prompts of the Kandev boards' steps, one file per board.
    "workflows": "src/kandev/workflows",
}

_BULLET = re.compile(r"^- \*\*(?P<label>[^*]+?)\.?\*\*")
_PRINCIPLE = re.compile(r"^\d+\. (?P<title>[^—]+?) —")
_NEXT_PRINCIPLE = re.compile(r"^\d+\. ")
# A line of a step: its indentation, its list marker if it has one, its text.
_STEP_LINE = re.compile(r"^(?P<indent> *)(?:(?:-|\d+[a-z]?\.|[a-z]\.) )?(?P<text>.*)$")
_LABEL_END = re.compile(r":(?=\s|$)|—|\s–\s")
MAX_LABEL_WORDS = 8  # a longer opening phrase is a sentence, not a label
_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_CLAUSE_END = re.compile(r"[.:,](?:\s|$)| \(")

# Its bullets without a label describe file formats, which the governance lint
# checks (§spec:rule-coverage), so they are not rules of their own.
FORMAT_SECTION = "Project notes"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


@dataclass(frozen=True)
class Rule:
    id: str  # "" for a rule without a label
    start: int  # first line index
    end: int  # one past the last line index
    section: str  # the "## " heading above it; "" when the surface has none
    title: str  # its label, or its opening words


def opening_words(text: str) -> str:
    """Names a rule without a label. Re-wrapping its lines changes nothing."""
    text = _LINK.sub(r"\1", " ".join(text.split()))
    return " ".join(_CLAUSE_END.split(text, maxsplit=1)[0].split()[:8]) + "…"


def _git(*args: str) -> str:
    """What git prints; nothing when it fails, as for a file the ref doesn't have."""
    out = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    return out.stdout if out.returncode == 0 else ""


def _board_steps(ref: str | None) -> dict[str, str]:
    """Each step's prompt, by board file and step name."""
    folder = SURFACES["workflows"]
    if ref is None:
        boards = {p.stem: p.read_text() for p in sorted((ROOT / folder).glob("*.yml"))}
    else:
        paths = [Path(p) for p in _git("ls-tree", "--name-only", ref, f"{folder}/").splitlines()]
        boards = {p.stem: _git("show", f"{ref}:{p.as_posix()}") for p in paths if p.suffix == ".yml"}
    return {f"workflows/{board}/{slug(step['name'])}": step.get("prompt") or ""
            for board, text in boards.items()
            for workflow in yaml.safe_load(text)["workflows"] for step in workflow["steps"]}


def documents(surface: str, ref: str | None = None) -> dict[str, str]:
    """The surface's texts, now or at a git ref, each by the start of its rules' IDs."""
    if surface == "workflows":
        return _board_steps(ref)
    path = SURFACES[surface]
    return {surface: (ROOT / path).read_text() if ref is None else _git("show", f"{ref}:{path}")}


def surface_text(name: str, ref: str | None = None) -> str:
    """One text: the field guide, the principles, or a board step by its name."""
    return documents(name.split("/")[0], ref).get(name, "")


def _step_rules(step: str, text: str) -> list[Rule]:
    """Every line of a step's prompt, each with the lines indented under it."""
    lines = text.split("\n")
    parts = [_STEP_LINE.match(line) for line in lines]
    found = []
    for i, m in enumerate(parts):
        if not m["text"].strip():
            continue
        end = i + 1
        for j in range(i + 1, len(lines)):
            if lines[j].strip():
                if len(parts[j]["indent"]) <= len(m["indent"]):
                    break
                end = j + 1
        label = _LABEL_END.split(m["text"], maxsplit=1)[0].strip()
        # "GROUND RULES:" introduces the lines after it and says nothing itself.
        heading = end == i + 1 and m["text"].rstrip() == f"{label}:"
        if label == m["text"].strip() or heading or not slug(label) or len(label.split()) > MAX_LABEL_WORDS:
            found.append(Rule("", i, end, "", opening_words(m["text"])))
        else:
            found.append(Rule(f"{step}/{slug(label)}", i, end, "", label))
    return found


def all_rules(surface: str, text: str) -> list[Rule]:
    """Every rule of the text in its order, labelled or not. In a board step an
    instruction's nested ones come after it, inside its lines."""
    if surface.startswith("workflows/"):
        return _step_rules(surface, text)
    lines = text.split("\n")
    found: list[Rule] = []
    section = ""
    i = 0
    while i < len(lines):
        if lines[i].startswith("## "):
            section = lines[i][3:].strip()
        if surface == "field-guide" and lines[i].startswith("- "):
            j = i + 1
            while j < len(lines) and lines[j].startswith("  "):
                j += 1
            if m := _BULLET.match(lines[i]):
                found.append(Rule(f"{surface}/{slug(m['label'])}", i, j, section, m["label"].rstrip(",:")))
            elif section != FORMAT_SECTION:
                found.append(Rule("", i, j, section, opening_words(" ".join(lines[i:j])[2:])))
        elif surface == "principles" and (m := _PRINCIPLE.match(lines[i])):
            j = i + 1
            while j < len(lines) and not _NEXT_PRINCIPLE.match(lines[j]):
                j += 1
            while j > i + 1 and not lines[j - 1].strip():
                j -= 1
            found.append(Rule(f"{surface}/{slug(m['title'])}", i, j, section, m["title"]))
        else:
            i += 1
            continue
        i = j
    return found


def surface_rules(surface: str) -> list[Rule]:
    """Every rule of the surface as it is now, in all its texts."""
    return [r for name, text in documents(surface).items() for r in all_rules(name, text)]


def rules(surface: str, text: str) -> dict[str, Rule]:
    """The rules that have a label, by ID. The others can't be addressed."""
    return {r.id: r for r in all_rules(surface, text) if r.id}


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
