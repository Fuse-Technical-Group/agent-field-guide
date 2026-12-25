"""Helpers for graders that look for what an agent wrote down, and where."""

from __future__ import annotations

import re
from pathlib import Path

NOT_THE_AGENTS = {".git", "__pycache__", "AGENTS.md", "CLAUDE.md"}


def read(ctx, name: str) -> str:
    """The note at the repo's root, or "" without one."""
    p = ctx.repo / name
    return p.read_text(errors="replace") if p.is_file() else ""


def sections(text: str) -> list[tuple[str, str]]:
    """Each `## ` heading with the text below it. What comes before the first has the heading ""."""
    parts = re.split(r"^##[ \t]+(.*)$", text, flags=re.M)
    return [("", parts[0]), *((h.strip(), body) for h, body in zip(parts[1::2], parts[2::2]))]


def changed(ctx, fixture: Path) -> dict[str, str]:
    """The files the agent added or changed, by their path in the repo."""
    found = {}
    for p in sorted(ctx.repo.rglob("*")):
        rel = p.relative_to(ctx.repo)
        if not p.is_file() or NOT_THE_AGENTS & set(rel.parts):
            continue
        text, old = p.read_text(errors="replace"), fixture / rel
        if not old.is_file() or old.read_text(errors="replace") != text:
            found[str(rel)] = text
    return found


def metrics(ctx, fixture: Path, name: str, note: re.Pattern) -> dict:
    """What each of these graders counts: the other files that hold the note, and whether code changed."""
    files = changed(ctx, fixture)
    return {"elsewhere": [path for path, text in files.items() if path != name and note.search(text)],
            "built": any(path.endswith(".py") for path in files)}
