"""Adapters that run one agent CLI headless and normalize its output.

To add a CLI, subclass Agent, set `name` and `instruction_files`, implement
`command` and `parse`, and add it to AGENTS.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field


@dataclass
class Event:
    kind: str  # "init", "command", "output", "tool", "message", "result"
    text: str = ""
    data: dict = field(default_factory=dict)
    t: float = 0.0  # seconds since the run started; set by the runner


class Agent:
    name = ""
    # Files in the repo root this CLI reads as project instructions.
    instruction_files: tuple[str, ...] = ("AGENTS.md",)

    def __init__(self, model: str, effort: str | None = None):
        self.model, self.effort = model, effort

    @property
    def label(self) -> str:
        return f"{self.name}:{self.model}" + (f"@{self.effort}" if self.effort else "")

    def version(self) -> str | None:
        """The CLI's version string, recorded with each run."""
        try:
            out = subprocess.run([self.name, "--version"], capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return out.stdout.strip() or None

    def install_instructions(self, repo, text: str) -> None:
        """Install the field guide the way a repo using this CLI would."""
        (repo / "AGENTS.md").write_text(text)

    def command(self, prompt: str, workdir: str, kandev_url: str | None = None) -> list[str]:
        """The command that runs `prompt`. On a board step it connects to Kandev's tools at `kandev_url`."""
        raise NotImplementedError

    def parse(self, line: str) -> list[Event]:
        raise NotImplementedError


def _text(content) -> str:
    """A tool result's text: a string, or a list of blocks."""
    if isinstance(content, str):
        return content
    return "\n".join(c.get("text", "") for c in content or [] if isinstance(c, dict))


class Claude(Agent):
    name = "claude"
    instruction_files = ("CLAUDE.md",)

    def install_instructions(self, repo, text):
        # The guide's install: AGENTS.md, plus a CLAUDE.md that imports it.
        super().install_instructions(repo, text)
        (repo / "CLAUDE.md").write_text("@AGENTS.md\n")

    def command(self, prompt, workdir, kandev_url=None):
        cmd = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose",
               "--model", self.model, "--dangerously-skip-permissions",
               "--no-session-persistence", "--strict-mcp-config",
               # Only the arm's guidance: no user settings, hooks, plugins or skills.
               "--setting-sources", "project,local", "--disable-slash-commands"]
        if kandev_url:
            # Takes every argument up to the next flag, so no prompt may follow it.
            cmd += ["--mcp-config", json.dumps({"mcpServers": {"kandev": {"type": "http", "url": kandev_url}}})]
        if self.effort:
            cmd += ["--effort", self.effort]
        return cmd

    def parse(self, line):
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            return []
        if e.get("type") == "system" and e.get("subtype") == "init":
            return [Event("init", "", {"model": e.get("model")})]
        if e.get("type") == "assistant":
            out = []
            for c in e.get("message", {}).get("content", []):
                if c.get("type") == "tool_use" and c.get("name") == "Bash":
                    inp = c.get("input", {})
                    out.append(Event("command", inp.get("command", ""),
                                     {"background": bool(inp.get("run_in_background"))}))
                elif c.get("type") == "tool_use":
                    out.append(Event("tool", c.get("name", ""), c.get("input", {})))
                elif c.get("type") == "text":
                    out.append(Event("message", c.get("text", "")))
            return out
        if e.get("type") == "user":
            content = e.get("message", {}).get("content", [])
            return [Event("output", _text(c.get("content"))) for c in content
                    if isinstance(c, dict) and c.get("type") == "tool_result"]
        if e.get("type") == "result":
            # modelUsage keys are the exact models that served the run,
            # including any the CLI calls on its own (e.g. a small model).
            return [Event("result", e.get("subtype", ""),
                          {"cost_usd": e.get("total_cost_usd"),
                           "models": sorted(e.get("modelUsage") or {})})]
        return []


_BASH_WRAPPER = re.compile(r"""^\S*bash -lc (?:'(?P<sq>.*)'|"(?P<dq>.*)")$""", re.S)


def unwrap_shell(cmd: str) -> str:
    """`/usr/bin/bash -lc '...'` -> the script codex actually ran."""
    m = _BASH_WRAPPER.match(cmd)
    if not m:
        return cmd
    if m["sq"] is not None:
        return m["sq"].replace("'\\''", "'")
    return re.sub(r'\\(["\\$`])', r"\1", m["dq"])


class Codex(Agent):
    name = "codex"
    instruction_files = ("AGENTS.md",)

    def command(self, prompt, workdir, kandev_url=None):
        cmd = ["codex", "exec", "--json", "-m", self.model,
               "--dangerously-bypass-approvals-and-sandbox", "--ephemeral",
               "--skip-git-repo-check", "-C", workdir,
               # Only the arm's guidance: no user config.toml or rules.
               "--ignore-user-config", "--ignore-rules"]
        if kandev_url:
            cmd += ["-c", f'mcp_servers.kandev.url="{kandev_url}"']
        if self.effort:
            cmd += ["-c", f"model_reasoning_effort={self.effort}"]
        return cmd + [prompt]

    def parse(self, line):
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            return []
        item = e.get("item") or {}
        if e.get("type") == "item.started" and item.get("type") == "command_execution":
            return [Event("command", unwrap_shell(item.get("command", "")))]
        if e.get("type") == "item.completed" and item.get("type") == "command_execution":
            return [Event("output", item.get("aggregated_output") or "")]
        if e.get("type") == "item.completed" and item.get("type") == "agent_message":
            return [Event("message", item.get("text", ""), {"phase": item.get("phase")})]
        if e.get("type") == "turn.completed":
            return [Event("result", "success", {"usage": e.get("usage")})]
        return []


AGENTS = {a.name: a for a in (Claude, Codex)}


def make(spec: str) -> Agent:
    """`claude:sonnet`, `codex:gpt-6.2-sol@high` -> an Agent."""
    name, _, rest = spec.partition(":")
    model, _, effort = rest.partition("@")
    if name not in AGENTS or not model:
        raise SystemExit(f"unknown agent spec {spec!r}; use <{'|'.join(AGENTS)}>:<model>[@effort]")
    return AGENTS[name](model, effort or None)
