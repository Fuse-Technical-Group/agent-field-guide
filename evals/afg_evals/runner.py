"""Run one trial: set up the repo, run the agent sandboxed, grade it."""

from __future__ import annotations

import json
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import guidance, sandbox
from .agents import Agent, Event
from .scenario import Scenario, rule_for_surface

ARMS = ("guided", "bare", "ablated")


@dataclass
class Context:
    """What a grader sees."""

    repo: Path  # same path inside and outside the sandbox
    tmp: Path  # host path of the sandbox's /tmp
    log: Path  # $AFG_EVAL_LOG: fixtures write facts here for the grader
    events: list[Event] = field(default_factory=list)
    exit_code: int | None = None
    timed_out: bool = False
    duration: float = 0.0

    def host(self, path: str) -> Path:
        """Map a path as the agent saw it to the host."""
        p = Path(path)
        if p == Path("/tmp") or Path("/tmp") in p.parents:
            return self.tmp / p.relative_to("/tmp")
        return p

    @property
    def commands(self) -> list[Event]:
        return [e for e in self.events if e.kind == "command"]

    @property
    def final_message(self) -> str:
        msgs = [e.text for e in self.events if e.kind == "message"]
        return msgs[-1] if msgs else ""

    def log_lines(self, name: str) -> list[str]:
        p = self.log / name
        return p.read_text().splitlines() if p.exists() else []


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def git_identity_set() -> bool:
    """Trials commit their fixture with the configured identity; there is no fallback."""
    return subprocess.run(["git", "var", "GIT_COMMITTER_IDENT"], capture_output=True).returncode == 0


def guidance_for(arm: str, surface: str, scenario: Scenario) -> str | None:
    if arm == "bare":
        return None
    text = guidance.surface_text(surface)
    if arm == "ablated":
        text = guidance.ablate(surface, text, rule_for_surface(scenario, surface))
    return text


def prepare(scenario: Scenario, agent: Agent, arm: str, surface: str, root: Path) -> Context:
    repo, tmp, log = root / "repo", root / "tmp", root / "log"
    shutil.copytree(scenario.fixture, repo, symlinks=True)
    tmp.mkdir()
    log.mkdir()
    text = guidance_for(arm, surface, scenario)
    if text is not None and surface == "field-guide":
        agent.install_instructions(repo, text)
    if scenario.setup:
        subprocess.run(["sh", str(scenario.setup)], cwd=repo, check=True,
                       env={**_env(), "AFG_EVAL_LOG": str(log),
                            "AFG_EVALS_DIR": str(Path(__file__).resolve().parents[1])})
    # Commit with whatever identity git is configured with; never supply one.
    for cmd in (["git", "init", "-q", "-b", "main"], ["git", "add", "-A"],
                ["git", "commit", "-q", "-m", "Initial commit"]):
        subprocess.run(cmd, cwd=repo, check=True, capture_output=True)
    return Context(repo=repo, tmp=tmp, log=log)


def prompt_for(arm: str, surface: str, scenario: Scenario) -> str:
    text = guidance_for(arm, surface, scenario)
    if text is not None and surface == "principles":
        # The Kandev boards inject shared prompts into the step prompt.
        return f"{text}\n\n---\n\n{scenario.prompt}"
    return scenario.prompt


def _env() -> dict:
    import os
    return dict(os.environ)


def run_trial(scenario: Scenario, agent: Agent, arm: str, surface: str,
              root: Path, keep: bool = False) -> dict:
    root.mkdir(parents=True)
    ctx = prepare(scenario, agent, arm, surface, root)
    cmd = sandbox.bwrap(agent.command(prompt_for(arm, surface, scenario), str(ctx.repo)),
                        repo=ctx.repo, tmp=ctx.tmp, log=ctx.log, hide_kvm=scenario.hide_kvm)
    started_at = utc_now()
    start = time.monotonic()
    raw = (root / "agent.jsonl").open("w")
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=(root / "agent.stderr").open("w"), text=True)
    def expire():
        # A timer, not a check per line: an agent that goes quiet still stops.
        ctx.timed_out = True
        proc.kill()

    watchdog = threading.Timer(scenario.timeout, expire)
    watchdog.start()
    try:
        for line in proc.stdout:
            raw.write(line)
            t = time.monotonic() - start
            for e in agent.parse(line):
                e.t = round(t, 1)
                ctx.events.append(e)
        ctx.exit_code = proc.wait()
    finally:
        watchdog.cancel()
        raw.close()
    ctx.duration = round(time.monotonic() - start, 1)
    with (root / "events.jsonl").open("w") as f:
        for e in ctx.events:
            f.write(json.dumps(e.__dict__) + "\n")
    try:
        verdict = scenario.grade(ctx)
    except Exception as exc:  # a grader bug must not lose the trial record
        verdict = {"passed": False, "details": f"grader error: {exc!r}", "error": True}
    cost = next((e.data.get("cost_usd") for e in reversed(ctx.events)
                 if e.kind == "result" and e.data.get("cost_usd") is not None), None)
    usage = next((e.data.get("usage") for e in reversed(ctx.events)
                  if e.kind == "result" and e.data.get("usage")), None)
    # Models the CLI says served the run; codex reports none, so the
    # requested model stands in.
    models = sorted({m for e in ctx.events for m in
                     ([e.data.get("model")] if e.kind == "init" else e.data.get("models", []))
                     if m}) or [agent.model]
    record = {
        "scenario": scenario.id, "rule": rule_for_surface(scenario, surface),
        "surface": surface, "arm": arm, "agent": agent.label, "models": models,
        "started_at": started_at,
        "passed": bool(verdict.get("passed")), "details": verdict.get("details", ""),
        "metrics": verdict.get("metrics", {}), "grader_error": bool(verdict.get("error")),
        "exit_code": ctx.exit_code, "timed_out": ctx.timed_out,
        "duration_s": ctx.duration, "cost_usd": cost, "usage": usage,
        "commands": len(ctx.commands),
        "dir": str(root),
    }
    if not keep:
        # Logs stay for review; the repo and /tmp are scratch.
        shutil.rmtree(ctx.repo, ignore_errors=True)
        shutil.rmtree(ctx.tmp, ignore_errors=True)
    return record
