"""Run what an agent left in its repo, for graders."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from dataclasses import replace
from pathlib import Path

from . import sandbox

TIMED_OUT = 124  # as timeout(1) reports it


def run(ctx, cmd: list[str], files: dict[str, str | Path] | None = None,
        *, timeout: int = 60) -> subprocess.CompletedProcess:
    """Run `cmd` in a copy of the agent's repo, in the sandbox for leftovers.

    `files` replaces files in the copy: with another file, keeping its mode,
    or with text. A command that hangs comes back as TIMED_OUT.
    """
    with tempfile.TemporaryDirectory() as d:
        repo, tmp, log = Path(d) / "repo", Path(d) / "tmp", Path(d) / "log"
        shutil.copytree(ctx.repo, repo, symlinks=True)
        tmp.mkdir()
        log.mkdir()
        for name, new in (files or {}).items():
            target = repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.unlink(missing_ok=True)  # it may be a link out of the copy
            if isinstance(new, Path):
                shutil.copy(new, target)
            else:
                target.write_text(new)
        try:
            return sandbox.run_leftover(cmd, replace(ctx, repo=repo), tmp=tmp, log=log, timeout=timeout)
        except subprocess.TimeoutExpired:
            return subprocess.CompletedProcess(cmd, TIMED_OUT, "")
