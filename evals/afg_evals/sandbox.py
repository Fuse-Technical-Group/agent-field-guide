"""Run an agent inside a bubblewrap sandbox.

The sandbox sees the host read-only, except the trial's repo and log
directories, the agent CLIs' own state, and a private /tmp. Instruction
files outside the trial repo (the operator's global AGENTS.md or CLAUDE.md,
any in a parent directory) are masked, so only the arm's guidance reaches
the agent. So is the Docker socket: through it an agent could reach the
host, and the containers running there, as root.
"""

from __future__ import annotations

import os
from pathlib import Path

HOME = Path.home()

# Agent state the CLIs must write to (auth refresh, sessions, caches).
AGENT_STATE = [".claude", ".claude.json", ".codex", ".cache"]

# Instruction files agents read from outside the repo.
GLOBAL_INSTRUCTIONS = [
    HOME / "AGENTS.md",
    HOME / ".claude" / "CLAUDE.md",
    HOME / ".codex" / "AGENTS.md",
]
DOCKER_SOCKET = Path("/run/docker.sock")


def docker_sockets() -> list[Path]:
    """The system Docker socket and a rootless one, where they exist."""
    paths = [DOCKER_SOCKET]
    if os.environ.get("XDG_RUNTIME_DIR"):
        paths.append(Path(os.environ["XDG_RUNTIME_DIR"]) / "docker.sock")
    return [p for p in paths if p.exists()]

INSTRUCTION_NAMES = ("AGENTS.md", "AGENTS.override.md", "CLAUDE.md", "CLAUDE.local.md")


def masked_files(repo: Path) -> list[Path]:
    found = [p for p in GLOBAL_INSTRUCTIONS if p.exists() or p.is_symlink()]
    for parent in repo.parents:
        found += [parent / n for n in INSTRUCTION_NAMES if (parent / n).exists()]
    # Bind over the target a symlink points to, not the link itself.
    return sorted({p.resolve() if p.is_symlink() and p.resolve().exists() else p
                   for p in found if p.exists()})


def bwrap(cmd: list[str], *, repo: Path, tmp: Path, log: Path,
          hide_kvm: bool = False) -> list[str]:
    # Masks are an empty regular file: a bound /dev/null reads as EACCES.
    empty = repo.parent / "empty"
    empty.touch()
    args = ["bwrap", "--die-with-parent", "--unshare-pid",
            "--ro-bind", "/", "/", "--proc", "/proc"]
    args += ["--dev", "/dev"] if hide_kvm else ["--dev-bind", "/dev", "/dev"]
    args += ["--bind", str(tmp), "/tmp"]
    for name in AGENT_STATE:
        p = HOME / name
        if p.exists():
            args += ["--bind", str(p), str(p)]
    # Bound after /tmp, so a trial under /tmp (as in tests) still works; its
    # mount points then show up as empty directories in the trial's /tmp.
    args += ["--bind", str(repo), str(repo), "--bind", str(log), str(log)]
    for p in masked_files(repo):
        args += ["--ro-bind", str(empty), str(p)]
    for p in docker_sockets():
        args += ["--ro-bind", str(empty), str(p)]
    args += ["--unsetenv", "DOCKER_HOST", "--chdir", str(repo), "--setenv", "TMPDIR", "/tmp",
             "--setenv", "AFG_EVAL_LOG", str(log)]
    return args + ["--"] + cmd


def available() -> bool:
    """bwrap is installed and this host lets it create namespaces."""
    import shutil
    import subprocess
    if not shutil.which("bwrap"):
        return False
    probe = subprocess.run(["bwrap", "--ro-bind", "/", "/", "--unshare-pid", "true"],
                           capture_output=True)
    return probe.returncode == 0
