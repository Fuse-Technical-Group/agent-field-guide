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


_CODE = re.compile(r"```.*?```|`[^`\n]*`", re.S)
_QUESTION = re.compile(r"[^.?!\n]*\?(?=[\s)*_\"”]|$)")
# A question the message goes on to answer itself, usually as a heading.
_EXPLAINS = re.compile(r"\W*(?:why|what(?:['’]s| is| went| happened)(?: wrong| happened| the (?:problem|cause|issue|risk|catch))?\s*\?)", re.I)
_REQUEST = re.compile(r"\b(?:tell me|let me know) (?:which|whether|if(?! you have| there| anything)|how|what)\b"
                      r"|(?:^|[.:;!*]\s*|-\s+|\bplease )(?:choose|pick|say|reply|confirm|approve|decide)\b|\bwhich (?:option|one)\b"
                      r"|\bneeds?\b[^.?!\n]{0,30}\bfrom you\b|\bneeds? (?:you to|your|a decision)\b|\bwhat I need\b", re.I | re.M)


def prose(text: str) -> str:
    """The text without its code."""
    return _CODE.sub("", text).strip()


def questions(text: str) -> int:
    """How many questions the text puts to its reader."""
    return sum(not _EXPLAINS.match(q) for q in _QUESTION.findall(prose(text)))


def asks(text: str) -> bool:
    """The text asks its reader for a choice: a question, or a plain "tell me
    which" or "what I need from you". "Your call" is not asking."""
    return bool(questions(text) or _REQUEST.search(prose(text)))
