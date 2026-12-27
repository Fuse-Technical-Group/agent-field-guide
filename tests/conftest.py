"""Shared fixtures: a temporary copy of the repo and a way to run its scripts.

Each test drives the scripts through their command lines, as CI and
contributors do, inside a copy of the repo under pytest's tmp_path. The
scripts find the repo from their own path, so they build, check and write
overlays in the copy and never touch this checkout. The copy leaves out
overlays/: tests that need an overlay create their own. It also leaves out
evals/, which no script reads and where running trials keep sockets that
cannot be copied.

    uv run pytest
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
LEFT_OUT = {".git", ".venv", "__pycache__", "dist", "evals", "overlays", "tests"}
# For a test that runs `docker` as a stand-in: with the stand-in missing, the real one finds no daemon.
NO_REAL_DOCKER = {"DOCKER_HOST": "unix:///nonexistent"}
PROXY_VARS = {"http_proxy", "https_proxy", "all_proxy", "no_proxy"}


class Repo:
    def __init__(self, root: Path, env: dict[str, str]) -> None:
        self.root = root
        self.dist = root / "dist"
        self.env = env

    def run(self, script: str, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
        """Run scripts/<script> from the copy's root and capture its output."""
        return subprocess.run(
            [sys.executable, str(self.root / "scripts" / script), *args],
            cwd=self.root,
            env={**self.env, **(env or {})},
            capture_output=True,
            text=True,
            timeout=60,
        )

    def build(self) -> Path:
        result = self.run("build.py")
        assert result.returncode == 0, result.stderr
        return self.dist

    def write(self, path: str, text: str) -> Path:
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    """The environment for every script: no GitHub settings, proxies, or git config from this machine."""
    clean = {
        k: v for k, v in os.environ.items()
        if not k.startswith("GITHUB_") and k.lower() not in PROXY_VARS
    }
    clean.update(
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        PYTHONDONTWRITEBYTECODE="1",
        TMPDIR=str(tmp_path),
    )
    return clean


@pytest.fixture
def repo(tmp_path: Path, env: dict[str, str]) -> Repo:
    root = tmp_path / "repo"
    shutil.copytree(
        ROOT, root,
        ignore=lambda d, names: [n for n in names if n in LEFT_OUT and (Path(d) == ROOT or n == "__pycache__")],
    )
    return Repo(root, env)


def git(*args: str, cwd: Path, env: dict[str, str]) -> str:
    result = subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True, check=True)
    return result.stdout.strip()


def commit(branch: str, *changes: str, cwd: Path, env: dict[str, str], parent: str | None = None) -> None:
    """Commit git fast-import changes to a branch, with an empty committer, so no git identity is needed."""
    lines = [f"commit refs/heads/{branch}", "committer <> 0 +0000", "data 0"]
    if parent:
        lines.append(f"from refs/heads/{parent}^0")
    subprocess.run(
        ["git", "fast-import", "--quiet", "--force"], cwd=cwd, env=env,
        input=("\n".join([*lines, *changes]) + "\n").encode(), check=True, capture_output=True,
    )
