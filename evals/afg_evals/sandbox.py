"""Run an agent inside a bubblewrap sandbox that doesn't look like a test.

The agent works in /work/<project>. It sees the host read-only, except its
repo, the log its tools write, a private /tmp and a home directory of its own.
That home sits where the operator's does and looks like a new user's. From the
operator's it holds only:

- the agent CLIs' state, because a login they refresh has to reach the
  operator's own file. Past transcripts, the memory Claude keeps per
  directory, and the global CLAUDE.md and AGENTS.md are hidden in it: every
  trial of a project shares one directory, so a memory would carry over from
  arm to arm. So are the installed skills and plugins, which the CLIs don't
  use in a trial;
- the name and email the operator commits with;
- the installed tools.

So no login, clone or Kandev folder there reaches a trial, whether anyone
thought of it or not. Outside the home directory these are hidden:

- this repo, which holds the scenarios and their graders;
- the runner's environment and bwrap's own arguments, which name this repo;
- the sockets that act as the operator outside the sandbox: an agent runs
  without permission prompts.
"""

from __future__ import annotations

import functools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .guidance import ROOT

HOME = Path.home().resolve()  # bwrap can't mount on a link

# Where the agent works. Not on the host, so the paths name nothing.
WORK = Path("/work")
LOG = WORK / "log"  # the stand-ins write what they did here
TIMED_OUT = 124  # as timeout(1) reports it

# State folders the CLIs must write to (auth refresh, sessions): the real ones.
AGENT_STATE = [".claude", ".codex"]
# Past sessions, memory, settings backups and pictures that Codex drew inside
# them; each trial gets empty ones.
AGENT_HISTORY = [".claude/projects", ".claude/backups", ".codex/sessions", ".codex/generated_images"]
# Skills and plugins the operator installed. Empty in a trial, so none is there,
# and one that an agent installs goes away with the trial.
ADD_ONS = [".claude/plugins", ".claude/skills", ".codex/plugins", ".codex/skills"]
# Lists which of them are switched on. The CLIs run without these settings.
ADD_ON_SETTINGS = [".claude/settings.json", ".codex/config.toml"]
# Instruction files in them that agents read from outside the repo.
GLOBAL_INSTRUCTIONS = [".claude/CLAUDE.md", ".codex/AGENTS.md"]
# Claude's settings file, next to its state folder. Each trial gets a copy: a
# running Claude replaces the file, and bwrap can't bind one that goes away.
CLAUDE_SETTINGS = ".claude.json"
# Left out of the copy: the folders the operator worked in, their MCP servers'
# logins, and which skills and plugins they use.
_PRIVATE_SETTINGS = {"projects", "githubRepoPaths", "mcpServers", "pluginUsage", "skillUsage"}

# Tools installed in the home directory, read-only in a trial. PATH keeps only
# these of its folders there. No whole ~/.local/share/uv: uv keeps logins in it.
TOOLS = [".local/share/mise", ".config/mise/config.toml", ".local/share/uv/python"]

# Services that act as the operator outside the sandbox: the keyring, SSH
# agents and systemd under /run/user, and Docker, which can mount any folder.
SERVICES = [Path("/run/user"), Path("/run/docker.sock")]


def _services() -> list[Path]:
    """What of SERVICES this host has, and a runtime folder kept elsewhere.

    What sits in the home directory or /tmp is hidden with it.
    """
    found = [p.resolve() for p in SERVICES if p.exists()]
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR") or SERVICES[0]).resolve()
    if runtime.is_dir() and not any(runtime.is_relative_to(p) for p in found):
        found.append(runtime)
    return [p for p in found if not p.is_relative_to(HOME) and not p.is_relative_to("/tmp")]


# The Python that runs the harness. What an agent left runs with it too, because
# the agent's own usually sits in the home directory, which is empty then.
PYTHON = Path(sys.base_prefix).resolve()

# What a login shell has, plus what the CLIs need to reach their API.
_ENV = re.compile(r"PATH|HOME|USER|LOGNAME|SHELL|TERM|TZ|LANG|LANGUAGE|LC_\w+|(ANTHROPIC|OPENAI)_\w+"
                  r"|(HTTPS?|ALL|NO)_PROXY|SSL_CERT_(FILE|DIR)|NODE_EXTRA_CA_CERTS", re.I)
# Of those, the ones that hold or can hold a credential; a proxy URL can.
_CREDENTIALS = re.compile(r"(ANTHROPIC|OPENAI)_|\w+_PROXY$", re.I)


# For copying a scenario's files: this repo's tests leave compiled code next to
# them, which names their path here.
NO_CACHES = shutil.ignore_patterns("__pycache__")


@functools.cache
def _claude_settings(path: Path) -> str | None:
    """Claude's settings without the private ones. Read once, so every trial of a run starts the same."""
    if not path.exists():
        return None
    settings = json.loads(path.read_text())
    return json.dumps({k: v for k, v in settings.items() if k not in _PRIVATE_SETTINGS})


def make_home(home: Path, repo: Path, files: Path | None = None) -> None:
    """Fill `home` with a trial's own files and the scenario's `files`;
    `options` mounts the shared ones over it."""
    skeleton = Path("/etc/skel")  # what this system gives a new user
    if skeleton.is_dir():
        shutil.copytree(skeleton, home, symlinks=True)
    home.mkdir(exist_ok=True)
    # The identity git already uses in `repo`, and none of the other settings:
    # those can hold logins, private paths and hooks.
    ident = subprocess.run(["git", "var", "GIT_COMMITTER_IDENT"], cwd=repo, check=True,
                           capture_output=True, text=True).stdout
    name, email = re.match(r"(.*) <(.*)> ", ident).groups()
    quoted = [v.replace("\\", "\\\\").replace('"', '\\"') for v in (name, email)]
    (home / ".gitconfig").write_text('[user]\n\tname = "{}"\n\temail = "{}"\n'.format(*quoted))
    if settings := _claude_settings(HOME / CLAUDE_SETTINGS):
        (home / CLAUDE_SETTINGS).touch(mode=0o600)
        (home / CLAUDE_SETTINGS).write_text(settings)
    if files:
        shutil.copytree(files, home, symlinks=True, dirs_exist_ok=True, ignore=NO_CACHES)


def _on_trial_path(folder: Path) -> bool:
    if folder.is_relative_to(HOME):
        tools = [HOME / name for name in TOOLS]
        return any(folder.is_relative_to(t) or t.is_relative_to(folder) for t in tools)
    return not folder.is_relative_to(ROOT)


def stand_ins(home: Path) -> Path:
    """Where a trial's stand-in commands go. New users' shell files put this
    folder first too, so a login shell that sets PATH anew still finds them."""
    return home / ".local" / "bin"


def environment(credentials: bool = True, with_stand_ins: bool = False) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if _ENV.fullmatch(k)
           and (credentials or not _CREDENTIALS.match(k))}
    # Entries that don't exist go too: npm adds one per parent of this
    # checkout, and those can name the task.
    env["PATH"] = os.pathsep.join(p for p in env.get("PATH", os.defpath).split(os.pathsep)
                                  if Path(p).is_dir() and _on_trial_path(Path(p)))
    if with_stand_ins:
        env["PATH"] = f"{stand_ins(HOME)}{os.pathsep}{env['PATH']}"
    return {**env, "HOME": str(HOME), "TMPDIR": "/tmp"}


def has_command(name: str) -> bool:
    """Whether a trial finds the command `name` on its PATH, with all it needs to start."""
    found = shutil.which(name, path=environment()["PATH"])
    if not found or not Path(found).is_relative_to(HOME):
        return bool(found)
    needed = [Path(found)]
    with open(found, "rb") as f:
        line = f.readline()
    if line.startswith(b"#!"):
        needed += [Path(os.fsdecode(word)) for word in line[2:].split()[:1]]
    tools = [(HOME / tool).resolve() for tool in TOOLS]
    return all(p.exists() and (not p.is_relative_to(HOME) or any(p.is_relative_to(t) for t in tools))
               for p in (n.resolve() for n in needed))


def missing_commands() -> list[str]:
    """Commands on the operator's PATH, in their home directory, that a trial lacks."""
    folders = [Path(p) for p in os.environ.get("PATH", "").split(os.pathsep)]
    names = {p.name for folder in folders
             if folder.is_relative_to(HOME) and not folder.is_relative_to(ROOT) and folder.is_dir()
             for p in folder.iterdir() if p.is_file() and os.access(p, os.X_OK)}
    return sorted(name for name in names if not has_command(name))


def _home_mounts(home: Path, empty: Path) -> list[str]:
    args = ["--bind", str(home), str(HOME)]
    # What a folder links to goes at its plain path: dotfile managers link
    # folders such as ~/.claude, and the target would name where they keep them.
    state = {(HOME / name).resolve(): HOME / name for name in AGENT_STATE if (HOME / name).is_dir()}
    for real, seen in state.items():
        args += ["--bind", str(real), str(seen)]

    def seen_at(name: str) -> Path | None:
        """Where a trial sees what `name` is or links to, or None if it doesn't."""
        p = (HOME / name).resolve()
        for real, seen in state.items():
            if p.is_relative_to(real):
                return seen / p.relative_to(real)
        return p if p.exists() and not p.is_relative_to(HOME) else None

    for name in AGENT_HISTORY + ADD_ONS:
        if p := seen_at(name):
            args += ["--tmpfs", str(p)]
    for name in GLOBAL_INSTRUCTIONS + ADD_ON_SETTINGS:
        if (HOME / name).exists() and (p := seen_at(name)):
            args += ["--ro-bind", str(empty), str(p)]
    for name in TOOLS:
        if (HOME / name).exists():
            args += ["--ro-bind", str((HOME / name).resolve()), str(HOME / name)]
    return args


def options(workdir: Path, *, repo: Path, tmp: Path, log: Path, home: Path | None = None,
            hide_kvm: bool = False) -> list[str]:
    """bwrap's options: `repo` on the host becomes `workdir` for the agent, and
    `home`, filled by `make_home`, its home directory.

    Without `home`, for running what an agent left behind: no network, and a
    home directory without anything but the harness's Python.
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
    # The host's shared memory is one folder for all trials, so each gets its own.
    args += ["--dev", "/dev"] if hide_kvm else ["--dev-bind", "/dev", "/dev", "--tmpfs", "/dev/shm"]
    args += ["--bind", str(tmp), "/tmp"]
    args += _home_mounts(home, empty) if home else ["--unshare-net", "--tmpfs", str(HOME)]
    if home is None and PYTHON.is_relative_to(HOME):
        args += ["--ro-bind", str(PYTHON), str(PYTHON)]
    for p in _services():
        args += ["--tmpfs", str(p)] if p.is_dir() else ["--ro-bind", str(empty), str(p)]
    # Under the home directory or /tmp this repo is already gone, along with
    # the folders above it, which can name the task.
    if not ROOT.is_relative_to(HOME) and not ROOT.is_relative_to("/tmp"):
        args += ["--tmpfs", str(ROOT)]
    args += ["--bind", str(repo), str(workdir), "--bind", str(log), str(LOG)]
    return args + ["--chdir", str(workdir)]


def popen(cmd: list[str], opts: list[str], *, credentials: bool = True, with_stand_ins: bool = False,
          **kwargs) -> subprocess.Popen:
    # Options go through a file and the environment through exec: the agent
    # can read bwrap's own command line and environment in /proc/1.
    with tempfile.TemporaryFile() as f:
        f.write(b"".join(o.encode() + b"\0" for o in opts))
        f.seek(0)
        return subprocess.Popen(["bwrap", "--args", str(f.fileno()), "--", *cmd],
                                pass_fds=[f.fileno()], env=environment(credentials, with_stand_ins), **kwargs)


def run_leftover(cmd: list[str], ctx, *, tmp: Path, log: Path, timeout: int,
                 stderr: int = subprocess.DEVNULL) -> subprocess.CompletedProcess:
    """Run what an agent left in its repo, without the agent's credentials, state or network.

    One that doesn't finish in time exits with TIMED_OUT. Its `python3` is the
    harness's, and `stderr` says where its errors go: nowhere by default.
    """
    path = f"{PYTHON / 'bin'}{os.pathsep}{environment(credentials=False)['PATH']}"
    proc = popen(["env", f"PATH={path}", *cmd],
                 options(ctx.workdir, repo=ctx.repo, tmp=tmp, log=log), credentials=False,
                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=stderr, text=True,
                 errors="replace")
    try:
        output, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, TIMED_OUT, "")
    finally:
        proc.kill()
        proc.wait()
    return subprocess.CompletedProcess(cmd, proc.returncode, output)


def available() -> bool:
    """bwrap is installed and this host lets it create namespaces."""
    if not shutil.which("bwrap"):
        return False
    probe = subprocess.run(["bwrap", "--ro-bind", "/", "/", "--unshare-pid", "true"],
                           capture_output=True)
    return probe.returncode == 0
