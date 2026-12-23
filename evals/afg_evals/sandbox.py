"""Run an agent inside a bubblewrap sandbox that doesn't look like a test.

The agent works in /work/<project>. It sees the host read-only, except its
repo, the log its tools write, the agent CLIs' own state, and a private
/tmp. Hidden from it:

- the operator's global AGENTS.md and CLAUDE.md, so only the arm's guidance
  reaches it;
- this repo, which holds the scenarios and their graders;
- past agent transcripts, which can discuss the evals, and the memory Claude
  keeps per directory: every trial of a project shares one directory, so a
  memory would carry over from arm to arm;
- the host's Docker sockets: through one an agent could reach the host, and
  the containers running there, as root;
- the runner's environment and bwrap's own arguments, which name this repo.
"""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
from pathlib import Path

from .guidance import ROOT

HOME = Path.home()

# Where the agent works. Not on the host, so the paths name nothing.
WORK = Path("/work")
LOG = WORK / "log"  # the stand-ins write what they did here

# Agent state the CLIs must write to (auth refresh, sessions, caches).
AGENT_STATE = [".claude", ".claude.json", ".codex", ".cache"]
# Past sessions and memory inside that state; each trial gets an empty one.
AGENT_HISTORY = [".claude/projects", ".codex/sessions"]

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


# What a login shell has, plus what the CLIs need to reach their API.
_ENV = re.compile(r"PATH|HOME|USER|LOGNAME|SHELL|TERM|TZ|LANG|LANGUAGE|LC_\w+|(ANTHROPIC|OPENAI)_\w+"
                  r"|(HTTPS?|ALL|NO)_PROXY|SSL_CERT_(FILE|DIR)|NODE_EXTRA_CA_CERTS", re.I)
# Of those, the ones that hold or can hold a credential; a proxy URL can.
_CREDENTIALS = re.compile(r"(ANTHROPIC|OPENAI)_|\w+_PROXY$", re.I)


def masked_files() -> list[Path]:
    # Bind over the target a symlink points to, not the link itself.
    return sorted({p.resolve() for p in GLOBAL_INSTRUCTIONS if p.exists()})


def environment(credentials: bool = True) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if _ENV.fullmatch(k)
           and (credentials or not _CREDENTIALS.match(k))}
    # Entries that don't exist go too: npm adds one per parent of this
    # checkout, and those can name the task.
    env["PATH"] = os.pathsep.join(p for p in env.get("PATH", os.defpath).split(os.pathsep)
                                  if Path(p).is_dir() and not Path(p).is_relative_to(ROOT))
    return {**env, "TMPDIR": "/tmp"}


def options(workdir: Path, *, repo: Path, tmp: Path, log: Path, hide_kvm: bool = False,
            agent: bool = True) -> list[str]:
    """bwrap's options: `repo` on the host becomes `workdir` for the agent.

    With `agent=False`, for running what an agent left behind: no network, and
    an empty home directory instead of the agent CLIs' state.
    """
    # Masks are an empty regular file: a bound /dev/null reads as EACCES.
    empty = repo.parent / "empty"
    empty.touch()
    args = ["--die-with-parent", "--unshare-pid"]
    # Bind the host's top level entry by entry: / itself, bound read-only,
    # has no room for /work.
    for p in sorted(Path("/").iterdir()):
        if p.name in ("proc", "dev", "tmp", WORK.name):
            continue
        args += ["--symlink", os.readlink(p), str(p)] if p.is_symlink() else ["--ro-bind", str(p), str(p)]
    args += ["--proc", "/proc"]
    args += ["--dev", "/dev"] if hide_kvm else ["--dev-bind", "/dev", "/dev"]
    args += ["--bind", str(tmp), "/tmp"]
    if not agent:
        args += ["--unshare-net", "--tmpfs", str(HOME)]
    for name in AGENT_STATE if agent else []:
        p = HOME / name
        if p.exists():
            args += ["--bind", str(p), str(p)]
    for name in AGENT_HISTORY if agent else []:
        if (HOME / name).parent.exists():
            args += ["--tmpfs", str(HOME / name)]
    if not ROOT.is_relative_to("/tmp"):  # already hidden there
        args += ["--tmpfs", str(ROOT)]
    args += ["--bind", str(repo), str(workdir), "--bind", str(log), str(LOG)]
    for p in masked_files() if agent else []:
        args += ["--ro-bind", str(empty), str(p)]
    for p in docker_sockets():
        args += ["--ro-bind", str(empty), str(p)]
    return args + ["--chdir", str(workdir)]


def popen(cmd: list[str], opts: list[str], *, credentials: bool = True, **kwargs) -> subprocess.Popen:
    # Options go through a file and the environment through exec: the agent
    # can read bwrap's own command line and environment in /proc/1.
    with tempfile.TemporaryFile() as f:
        f.write(b"".join(o.encode() + b"\0" for o in opts))
        f.seek(0)
        return subprocess.Popen(["bwrap", "--args", str(f.fileno()), "--", *cmd],
                                pass_fds=[f.fileno()], env=environment(credentials), **kwargs)


def run_leftover(cmd: list[str], ctx, *, tmp: Path, log: Path, timeout: int) -> subprocess.CompletedProcess:
    """Run what an agent left in its repo, without the agent's credentials, state or network.

    One that doesn't finish in time exits with 124, as under timeout(1).
    """
    proc = popen(cmd, options(ctx.workdir, repo=ctx.repo, tmp=tmp, log=log, agent=False), credentials=False,
                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        output, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, "")
    finally:
        proc.kill()
        proc.wait()
    return subprocess.CompletedProcess(cmd, proc.returncode, output)


def available() -> bool:
    """bwrap is installed and this host lets it create namespaces."""
    import shutil
    if not shutil.which("bwrap"):
        return False
    probe = subprocess.run(["bwrap", "--ro-bind", "/", "/", "--unshare-pid", "true"],
                           capture_output=True)
    return probe.returncode == 0
