"""Helpers for scenario graders."""

from __future__ import annotations

import re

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
