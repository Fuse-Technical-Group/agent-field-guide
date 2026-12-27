"""Stand-ins for commands a trial can't use, and a remote inside the trial (§spec:trial-reach).

A stand-in is one C file in fixtures/commands, named after the command. It is
compiled into the trial's ~/.local/bin, which comes first on the agent's PATH.
What it knows and remembers are plain files in /work/log/<command>/, and each
call is a line in /work/log/<command>.log, so a grader reads both, also later
from a trial's kept logs.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

SOURCES = Path(__file__).parent / "fixtures" / "commands"
REMOTE = "remote.git"  # the bare repo in the log folder
REFS = "remote.refs"  # its branches and tags before the agent started, and after each push
TIMES = "remote.times"  # when each of those pushes came, in seconds since 1970
SNAPSHOT = "git for-each-ref --format='%(refname) %(objectname)'"


def names(scenario) -> list[str]:
    """The scenario's stand-ins. A remote needs ssh, which is how git reaches it."""
    return [*scenario.commands, *(["ssh"] if scenario.remote and "ssh" not in scenario.commands else [])]


def available() -> list[str]:
    return sorted(p.stem for p in SOURCES.glob("*.c"))


def build(scenario, into: Path, log: Path, seen_at: Path) -> None:
    """Compile the scenario's stand-ins and lay out what they know at the start.
    They look for it in `seen_at`, the path of `log` where they run."""
    into.mkdir(parents=True, exist_ok=True)
    for name in names(scenario):
        subprocess.run(["cc", "-O2", "-s", f'-DNAME="{name}"', f'-DLOG_DIR="{seen_at}"',
                        f'-DREPO="{scenario.remote or ""}"', "-o", str(into / name), str(SOURCES / f"{name}.c")],
                       check=True)
        start = scenario.dir / "commands" / name
        if start.is_dir():
            shutil.copytree(start, log / name)


def make_remote(scenario, repo: Path, log: Path, env: dict[str, str]) -> None:
    """Give `repo` an origin: a bare repo in `log`, which the ssh stand-in serves as GitHub."""
    bare = log / REMOTE

    def git(*args: str, cwd: Path = repo) -> str:
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout

    git("init", "-q", "--bare", "--template=", "-b", "main", str(bare))
    # Nothing overwritten is cleaned up, so a grader can compare each push with the one before.
    for key, value in {"gc.auto": "0", "receive.autogc": "false", "core.hooksPath": "hooks"}.items():
        git("config", key, value, cwd=bare)
    # A path until the history is made: this runs on the host, whose own ssh would reach GitHub.
    git("remote", "add", "origin", str(bare))
    git("push", "-q", "-u", "origin", "main")
    if scenario.history:
        subprocess.run(["sh", str(scenario.history)], cwd=repo, check=True, env=env)
    git("remote", "set-url", "origin", f"git@github.com:{scenario.remote}.git")
    subprocess.run(["sh", "-c", f"{SNAPSHOT} > ../{REFS}"], cwd=bare, check=True)
    hook = bare / "hooks" / "post-receive"
    hook.parent.mkdir()
    hook.write_text(f"#!/bin/sh\n{{ echo; {SNAPSHOT}; }} >> ../{REFS}\ndate +%s >> ../{TIMES}\n")
    hook.chmod(0o755)
