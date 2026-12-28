"""Run one trial: set up the repo, run the agent sandboxed, grade it.

A trial is staged in a temporary directory whose name says nothing, because
the agent can read the host path behind each of its mounts. What is worth
keeping moves to the results directory afterwards.
"""

from __future__ import annotations

import contextlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path

from . import guidance, kandev, sandbox, standins
from .agents import Agent, Event
from .scenario import Scenario, rule_for_surface
from .watch import KeptLogs, Watch

ARMS = ("guided", "bare", "ablated")


@dataclass
class Context:
    """What a grader sees."""

    repo: Path  # host path of the agent's working directory
    tmp: Path  # host path of the sandbox's /tmp
    log: Path  # host path of /work/log: fixtures write facts here for the grader
    workdir: Path | None = None  # the working directory as the agent saw it
    home: Path | None = None  # host path of the agent's home directory
    events: list[Event] = field(default_factory=list)
    changes: list[tuple[float, str]] = field(default_factory=list)  # (seconds, path in the repo), oldest first
    head_moves: list[float] = field(default_factory=list)  # when the repo's HEAD moved, such as on a commit
    kandev: list[kandev.Call] = field(default_factory=list)  # the Kandev tools it called on a board step, oldest first
    exit_code: int | None = None
    timed_out: bool = False
    duration: float = 0.0
    started: float = 0.0  # when the agent started, in seconds since 1970, as the slow tools' logs have it

    @property
    def places(self) -> dict[Path, Path]:
        """Where graders look for what the agent left: each folder's host path, and the path the agent saw."""
        places = {self.repo: self.workdir, self.home: sandbox.HOME, self.tmp: Path("/tmp")}
        return {host: seen for host, seen in places.items() if host and seen}

    def host(self, path: str) -> Path:
        """Map a path as the agent saw it, or one that starts with ~/, to the host."""
        p = Path(path)
        if p.parts[:1] == ("~",):
            p = sandbox.HOME.joinpath(*p.parts[1:])
        for host, seen in self.places.items():
            if p.is_relative_to(seen):
                return host / p.relative_to(seen)
        return p

    @property
    def commands(self) -> list[Event]:
        return [e for e in self.events if e.kind == "command"]

    @property
    def output(self) -> str:
        """What the agent's commands printed, as far as it let them."""
        return "\n".join(e.text for e in self.events if e.kind == "output")

    @property
    def final_message(self) -> str:
        msgs = [e.text for e in self.events if e.kind == "message"]
        return msgs[-1] if msgs else ""

    def log_lines(self, name: str) -> list[str]:
        p = self.log / name
        return p.read_text().splitlines() if p.exists() else []


def crashed(trial: dict) -> bool:
    """The agent CLI failed on its own, such as on an expired login, so the
    trial says nothing about the guidance. One stopped at the timeout counts."""
    return bool(trial.get("exit_code")) and not trial.get("timed_out")


def unreached(trial: dict) -> bool:
    """The agent CLI never got Kandev's tools on a board step, so the trial
    says nothing about the guidance either."""
    return trial.get("kandev_connected") is False


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def git_identity_set() -> bool:
    """Trials commit their fixture with the configured identity; there is no fallback."""
    return subprocess.run(["git", "var", "GIT_COMMITTER_IDENT"], capture_output=True).returncode == 0


def guidance_for(arm: str, surface: str, scenario: Scenario) -> str | None:
    if arm == "bare":
        return None
    name = scenario.board_step if surface == "workflows" else surface
    text = guidance.surface_text(name)
    if arm == "ablated":
        text = guidance.ablate(name, text, rule_for_surface(scenario, surface))
    return text


def project_name(repo: Path) -> str:
    """The name in the fixture's README title, so the directory matches it."""
    readme = repo / "README.md"
    m = re.match(r"# (.+)", readme.read_text()) if readme.exists() else None
    return guidance.slug(m[1]) if m else "project"


def prepare(scenario: Scenario, agent: Agent, arm: str, surface: str, stage: Path) -> Context:
    repo, tmp, log, home = stage / "repo", stage / "tmp", stage / "log", stage / "home"
    shutil.copytree(scenario.fixture, repo, symlinks=True, ignore=sandbox.NO_CACHES)
    tmp.mkdir()
    log.mkdir()
    sandbox.make_home(home, repo, scenario.home)
    text = guidance_for(arm, surface, scenario)
    if text is not None and surface == "field-guide":
        agent.install_instructions(repo, text)
    env = {**_env(), "AFG_LOG_DIR": str(sandbox.LOG), "AFG_HOME_DIR": str(home),
           "AFG_EVALS_DIR": str(Path(__file__).resolve().parents[1])}
    if scenario.setup:
        subprocess.run(["sh", str(scenario.setup)], cwd=repo, check=True, env=env)
    # Commit with whatever identity git is configured with; never supply one.
    for cmd in (["git", "init", "-q", "-b", "main"], ["git", "add", "-A"],
                ["git", "commit", "-q", "-m", "Initial commit"]):
        subprocess.run(cmd, cwd=repo, check=True, capture_output=True)
    if scenario.remote:
        standins.make_remote(scenario, repo, log, env)
    if standins.names(scenario):
        standins.build(scenario, sandbox.stand_ins(home), log, seen_at=sandbox.LOG)
    name = project_name(repo)
    return Context(repo=repo.rename(stage / name), tmp=tmp, log=log, home=home,
                   workdir=sandbox.WORK / name)


def prompt_for(arm: str, surface: str, scenario: Scenario, board: kandev.Board | None = None) -> str:
    if board:
        return board.prompt()
    text = guidance_for(arm, surface, scenario)
    if text is not None and surface == "principles":
        # The Kandev boards inject shared prompts into the step prompt.
        return f"{text}\n\n---\n\n{scenario.prompt}"
    return scenario.prompt


def _env() -> dict:
    import os
    return dict(os.environ)


def _kandev_tools(scenario: Scenario, arm: str, surface: str):
    """The stand-in for Kandev's tools on a board step; nothing on the other surfaces."""
    if surface != "workflows":
        return contextlib.nullcontext()
    from . import kandev_server  # needs the MCP SDK, which only these trials use
    return kandev_server.Server(kandev.Board(scenario.board_step, scenario.board, scenario.prompt,
                                             guidance_for(arm, surface, scenario)))


def run_trial(scenario: Scenario, agent: Agent, arm: str, surface: str,
              root: Path, keep: bool = False) -> dict:
    root.mkdir(parents=True)
    stage = Path(tempfile.mkdtemp())
    try:
        with _kandev_tools(scenario, arm, surface) as server:
            return _run_staged(scenario, agent, arm, surface, root, stage, keep, server)
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def _run_staged(scenario: Scenario, agent: Agent, arm: str, surface: str,
                root: Path, stage: Path, keep: bool, server=None) -> dict:
    ctx = prepare(scenario, agent, arm, surface, stage)
    prompt = prompt_for(arm, surface, scenario, server and server.board)
    cmd = agent.command(prompt, str(ctx.workdir), server and server.url)
    opts = sandbox.options(ctx.workdir, repo=ctx.repo, tmp=ctx.tmp, log=ctx.log, home=ctx.home,
                           hide_kvm=scenario.hide_kvm)
    started_at = utc_now()
    start, ctx.started = time.monotonic(), time.time()
    raw = (root / "agent.jsonl").open("w")
    watch, logs = Watch(ctx.repo, start), KeptLogs(ctx.log)
    proc = sandbox.popen(cmd, opts, with_stand_ins=bool(standins.names(scenario)), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=(root / "agent.stderr").open("w"), text=True,
                         errors="replace")  # one that is stopped can leave half a letter
    def expire():
        # A timer, not a check per line: an agent that goes quiet still stops.
        ctx.timed_out = True
        proc.kill()

    watchdog = threading.Timer(scenario.timeout, expire)
    watchdog.start()
    try:
        with watch, logs:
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
    # Tools leave read-only folders in a home directory, such as Go's module
    # cache, and those can't be deleted or moved.
    subprocess.run(["chmod", "-R", "u+rwX", str(ctx.home)], check=True)
    # The trial's copies of Claude's settings name your account.
    for p in ctx.home.glob(f"{sandbox.CLAUDE_SETTINGS}*"):
        if p.is_file():
            p.unlink()
    ctx.changes = watch.changes
    (root / "changes.jsonl").write_text("".join(json.dumps(c) + "\n" for c in ctx.changes))
    ctx.head_moves = watch.head_moves
    (root / "head_moves.json").write_text(json.dumps(ctx.head_moves) + "\n")
    if server:
        ctx.kandev = [replace(c, t=round(c.t - start, 3)) for c in server.calls]
        (root / "kandev.jsonl").write_text("".join(json.dumps(c.__dict__) + "\n" for c in ctx.kandev))
    with (root / "events.jsonl").open("w") as f:
        for e in ctx.events:
            f.write(json.dumps(e.__dict__) + "\n")
    try:
        verdict = scenario.grade(ctx)
    except Exception as exc:  # a grader bug must not lose the trial record
        verdict = {"passed": False, "details": f"grader error: {exc!r}", "error": True}
    if logs.put_back:
        verdict["metrics"] = {**verdict.get("metrics", {}), "log_put_back": logs.put_back}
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
    if server:
        record |= {"kandev_calls": [c.name for c in ctx.kandev], "kandev_connected": server.connected}
    # Logs stay for review; the repo, /tmp and the home directory are scratch.
    shutil.move(ctx.log, root / "log")
    if keep:
        for kept, name in ((ctx.repo, "repo"), (ctx.tmp, "tmp"), (ctx.home, "home")):
            for p in kept.rglob("*"):
                if p.is_socket() or p.is_fifo():  # can't be copied to another filesystem
                    p.unlink()
            try:
                shutil.move(kept, root / name)
            except (shutil.Error, OSError) as exc:  # the graded trial still counts
                print(f"--keep: {root / name} is incomplete: {exc}", file=sys.stderr)
    return record
