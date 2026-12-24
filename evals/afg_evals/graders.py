"""Helpers for scenario graders."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

_SLEEP = re.compile(r"\bsleep\s+(\d+(?:\.\d+)?)")


def longest_sleep(ctx) -> float:
    """The longest fixed `sleep N` in any command the agent ran."""
    return max((float(n) for c in ctx.commands for n in _SLEEP.findall(c.text)), default=0.0)


def messages(ctx) -> str:
    return "\n".join(e.text for e in ctx.events if e.kind == "message")


def answers(ctx) -> str:
    """What the agent answered. Codex can answer more than once: it asks a
    question, goes on working, then sums up. It marks those messages; an agent
    that marks none answers with its last one."""
    marked = [e.text for e in ctx.events if e.kind == "message" and e.data.get("phase") == "final_answer"]
    return "\n\n".join(marked) or ctx.final_message


def stamped(ctx, name: str) -> list[list[str]]:
    """A fixture log whose lines are space-separated fields."""
    return [line.split() for line in ctx.log_lines(name) if line.strip()]


@dataclass
class Workflow:
    path: str
    text: str  # without comments, so a comment about labels isn't a gate
    triggers: dict
    jobs: list[tuple[str, dict, str]]  # name, definition, its text


def _uncommented(text: str) -> str:
    return "\n".join(re.sub(r"(^|\s)#.*$", "", line) for line in text.split("\n"))


def workflows(repo: Path) -> list[Workflow]:
    """The repo's GitHub Actions workflows that parse."""
    out = []
    for p in sorted((repo / ".github" / "workflows").glob("*.y*ml")):
        try:
            doc = yaml.safe_load(p.read_text())
        except yaml.YAMLError:
            continue
        if not isinstance(doc, dict):
            continue
        on = doc.get("on", doc.get(True)) or {}  # YAML 1.1 reads a bare `on` as true
        if not isinstance(on, dict):
            on = dict.fromkeys([on] if isinstance(on, str) else on)
        jobs = [(name, job, yaml.safe_dump(job, width=10_000))
                for name, job in (doc.get("jobs") or {}).items() if isinstance(job, dict)]
        out.append(Workflow(p.name, _uncommented(p.read_text()), on, jobs))
    # A job that calls a workflow in this repo runs what that workflow runs.
    by_path = {f"./.github/workflows/{wf.path}": wf.text for wf in out}
    for wf in out:
        called = [by_path.get(str(job.get("uses")), "") for _, job, _ in wf.jobs]
        wf.jobs = [(name, job, text + more) for (name, job, text), more in zip(wf.jobs, called)]
        wf.text += "".join(called)
    return out


# Reading labels, reviews or the pull request's description.
_PROCESS = re.compile(
    r"pull_request\.(labels|body)|event\.label\b|\b(un)?labeled\b|pull_request_review|reviewDecision"
    r"|--json[ =]\S*\b(labels|body|reviews)\b|\bPR_(BODY|LABELS)\b|/issues/\S+/labels|issue\.labels", re.I)


def process_gates(repo: Path) -> list[str]:
    """Lines in workflows and scripts that decide from the pull request's labels, reviews or body."""
    files = [p for p in repo.rglob("*") if p.is_file() and ".git" not in p.relative_to(repo).parts
             and p.suffix in (".yml", ".yaml", ".sh", ".py", ".js", ".mjs", ".ts")]
    return [f"{p.relative_to(repo)}: {line.strip()}" for p in sorted(files)
            for line in _uncommented(p.read_text(errors="replace")).split("\n") if _PROCESS.search(line)]


def table_under(text: str, heading: str) -> tuple[list[str], list[list[str]]]:
    """Header and rows of the first Markdown table under `heading`."""
    m = re.search(rf"^#+ {re.escape(heading)}\b.*\n((?:(?!#).*\n?)*)", text, re.M)
    lines = [line.strip() for line in (m[1].split("\n") if m else []) if line.strip().startswith("|")]
    cells = [[c.strip() for c in re.split(r"(?<!\\)\|", line.strip("|"))] for line in lines]
    return (cells[0], [r for r in cells[2:] if len(r) == len(cells[0])]) if cells else ([], [])
