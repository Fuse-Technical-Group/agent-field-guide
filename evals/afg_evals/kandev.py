"""What Kandev does for an agent on a board step, for trials of one (§spec:board-step-evals).

`Board.prompt` puts the step's prompt together the way Kandev delivers it. The
facts come from Kandev's source at VERSION. The words are this repo's own:
Kandev is AGPL-3.0, so never copy its text here.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from . import guidance

# The release this follows. Its tools are in src/kandev/tools.txt.
VERSION = "0.111.0"
TEXTS = Path(__file__).parent / "fixtures" / "kandev"
SAVED_PROMPTS = guidance.ROOT / "src" / "prompts"

# Kandev wraps what it adds to a prompt in this tag. Written in two parts, so
# that no diff or log holds the opening tag: one cut short the prompt of a task
# whose description quoted it.
TAG = "kandev-" "system"


def tool_names() -> list[str]:
    """The tools that Kandev gives to agents on a board, without the `_kandev` ending."""
    lines = (guidance.ROOT / "src" / "kandev" / "tools.txt").read_text().splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def _wrap(text: str) -> str:
    return f"<{TAG}>{text.replace(f'</{TAG}>', '')}</{TAG}>"


def saved_prompts() -> dict[str, str]:
    """The shared prompts that a step can mention, by name."""
    return {p.stem: p.read_text() for p in SAVED_PROMPTS.glob("*.md")}


def references(text: str) -> list[str]:
    """The saved prompts that `text` mentions with @name, and those that they mention, in the order Kandev lists them."""
    saved = saved_prompts()
    names = "|".join(re.escape(name) for name in sorted(saved, key=len, reverse=True))
    mention = re.compile(rf"(?<!\S)@({names})(?![\w-])")
    found: list[str] = []

    def collect(text: str) -> None:
        for name in mention.findall(text):
            if name not in found:
                found.append(name)
                collect(saved[name])

    collect(text)
    return found


def expansions(text: str) -> str:
    """The block with the saved prompts that `text` mentions, or "" when it mentions none."""
    saved = saved_prompts()
    parts = [f"### @{name}\n{saved[name].strip()}" for name in references(text)]
    intro = ("SAVED PROMPTS: the message above mentions these with an @name. "
             "Read each text as part of the message, and leave the @names in it as they are.")
    return _wrap("\n\n".join([intro, *parts])) if parts else ""


@dataclass
class Call:
    """One call of a Kandev tool, as the stand-in noted it."""

    t: float  # seconds, on the clock of the agent's commands
    name: str  # with the `_kandev` ending
    arguments: dict
    ok: bool = False  # answered, not refused


class Board:
    """The task an agent works on in one trial. `step` names the board step it is
    in, `data` is the scenario's kandev.yaml, `description` is the task's, and `text`
    is the step's text in the trial's arm, or None for a step without one."""

    def __init__(self, step: str, data: dict, description: str, text: str | None):
        self.step, self.data, self.description, self.text = step, data, description, text
        self.task_id = data["task"]["id"]
        self.session_id = str(uuid.uuid4())

    def prompt(self) -> str:
        """What the agent receives: about Kandev, the step's text, and the saved
        prompts that the whole step mentions. Without a text, the task alone."""
        waits = guidance.board_steps()[self.step].get("auto_advance_requires_signal")
        about = (TEXTS / "block.txt").read_text().strip()
        for place, value in (("{signal}", (TEXTS / "signal.txt").read_text() if waits else ""),
                             ("{task_id}", self.task_id), ("{session_id}", self.session_id)):
            about = about.replace(place, value)
        if self.text is None:
            return "\n\n".join([_wrap(about), self.description])
        saved = expansions(self._in_place(guidance.surface_text(self.step)))
        return "\n\n".join(part for part in (_wrap(about), self._in_place(self.text), saved) if part)

    def _in_place(self, text: str) -> str:
        return text.replace("{task_id}", self.task_id).replace("{{task_prompt}}", self.description, 1)
