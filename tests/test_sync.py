"""src/agents-md/sync.sh: install, append, replace, already latest, malformed markers, and AFG_SOURCE.

sync.sh fetches `main` from AFG_REMOTE and reads dist/agents-md/. Here the
remote is a local git repository holding the temporary repo with its build
under dist/, as main holds it. Its `main` is a lightweight tag pointing at
that tree rather than a branch, because a commit needs an author identity
and the tests set none; `git fetch <remote> main` reads either the same way.

The guide's update check runs the commands in its "Keeping this guide
current" section against the same remote.

With AFG_SOURCE set, sync.sh reads the files from that directory instead,
which is how this repo regenerates its own AGENTS.md. Those tests point
AFG_REMOTE at a path that doesn't exist, so any fetch fails them.
"""

import re
import subprocess
from pathlib import Path

import pytest

from conftest import git

START = "<!-- agent-field-guide:start"
END = "<!-- agent-field-guide:end -->"
URL = "https://github.com/Fuse-Technical-Group/agent-field-guide.git"


class Remote:
    def __init__(self, repo, path: Path, env: dict[str, str]) -> None:
        self.repo = repo
        self.path = path
        self.env = env
        git("init", "-q", "--bare", str(path), cwd=path.parent, env=env)

    def publish(self, guide: str | None = None) -> str:
        """Build the repo, optionally with new guide text, and point main at it. Returns the guide version."""
        root = self.repo.root
        src = root / "src" / "agents-md" / "field-guide.md"
        if guide is not None:
            src.write_text(guide)
        self.repo.build()
        env = {**self.env, "GIT_INDEX_FILE": str(self.path.parent / "index")}
        tree_args = ["--git-dir", str(self.path), "--work-tree", str(root)]
        git(*tree_args, "add", "-A", cwd=root, env=env)
        tree = git(*tree_args, "write-tree", cwd=root, env=env)
        git("--git-dir", str(self.path), "tag", "-f", "main", tree, cwd=root, env=self.env)
        return git("hash-object", str(src), cwd=root, env=self.env)

    def file(self, name: str) -> str:
        return (self.repo.dist / "agents-md" / name).read_text()

    def block(self, version: str) -> str:
        return f"{START} version={version} -->\n\n{self.file('field-guide.md')}\n{END}\n"


@pytest.fixture
def remote(repo, env, tmp_path) -> Remote:
    return Remote(repo, tmp_path / "remote.git", env)


@pytest.fixture
def target(tmp_path) -> Path:
    path = tmp_path / "target"
    path.mkdir()
    return path


def sync(repo, remote, target: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["sh", str(repo.root / "src" / "agents-md" / "sync.sh")],
        cwd=target,
        env={**remote.env, "AFG_REMOTE": str(remote.path)},
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_a_fresh_install_adds_the_starter_and_claude_md(repo, remote, target):
    remote.publish()
    result = sync(repo, remote, target)
    assert result.returncode == 0, result.stderr
    assert (target / "AGENTS.md").read_text() == remote.file("AGENTS.md")
    assert (target / "CLAUDE.md").read_text() == remote.file("CLAUDE.md")
    assert "added AGENTS.md" in result.stdout


def test_the_guide_is_appended_to_an_agents_md_without_markers(repo, remote, target):
    version = remote.publish()
    (target / "CLAUDE.md").write_text("@AGENTS.md\n")
    (target / "AGENTS.md").write_text("# Our rules\n\n- Be kind.\n")
    result = sync(repo, remote, target)
    assert result.returncode == 0, result.stderr
    assert (target / "AGENTS.md").read_text() == "# Our rules\n\n- Be kind.\n\n" + remote.block(version)
    assert "appended" in result.stdout


def test_a_newer_guide_replaces_only_the_text_between_markers(repo, remote, target):
    old = remote.publish()
    assert sync(repo, remote, target).returncode == 0
    agents = target / "AGENTS.md"
    agents.write_text("Rules above.\n\n" + agents.read_text() + "\nRules below.\n")
    new = remote.publish(remote.file("field-guide.md") + "\nA new rule.\n")
    assert new != old
    result = sync(repo, remote, target)
    assert result.returncode == 0, result.stderr
    text = agents.read_text()
    assert text.startswith("Rules above.\n\n")
    assert text.endswith(remote.block(new) + "\nRules below.\n")
    assert f"version={old}" not in text
    assert f"updated the field guide in AGENTS.md to {new}" in result.stdout


def test_an_up_to_date_guide_is_left_alone(repo, remote, target):
    remote.publish()
    assert sync(repo, remote, target).returncode == 0
    before = (target / "AGENTS.md").read_bytes()
    result = sync(repo, remote, target)
    assert result.returncode == 0, result.stderr
    assert "already has the latest field guide" in result.stdout
    assert (target / "AGENTS.md").read_bytes() == before


@pytest.mark.parametrize(
    "text, message",
    [
        (f"{START} version=a -->\nold\n{END}\n{START} version=b -->\nold\n{END}\n", "expected one of each"),
        (f"Intro\n{END}\nold\n{START} version=a -->\n", "end marker comes before the start marker"),
    ],
    ids=["two blocks", "end before start"],
)
def test_malformed_markers_stop_without_changing_the_file(repo, remote, target, text, message):
    remote.publish()
    (target / "CLAUDE.md").write_text("@AGENTS.md\n")
    (target / "AGENTS.md").write_text(text)
    result = sync(repo, remote, target)
    assert result.returncode == 1
    assert message in result.stderr
    assert (target / "AGENTS.md").read_text() == text


def test_an_existing_claude_md_without_the_import_is_kept(repo, remote, target):
    remote.publish()
    (target / "CLAUDE.md").write_text("# Ours\n")
    result = sync(repo, remote, target)
    assert result.returncode == 0, result.stderr
    assert (target / "CLAUDE.md").read_text() == "# Ours\n"
    assert "doesn't import AGENTS.md" in result.stdout


def update_check(repo, remote, command: str) -> subprocess.CompletedProcess:
    """Run the guide's update check against the remote, with `command` in place of rev-parse."""
    guide = (repo.root / "src" / "agents-md" / "field-guide.md").read_text()
    section = guide.split("## Keeping this guide current", 1)[1]
    script = re.search(r"```shell\n(.*?)```", section, re.S)[1]
    assert URL in script
    script = script.replace(URL, str(remote.path)).replace(" rev-parse ", f" {command} ")
    return subprocess.run(["sh", "-c", script], env=remote.env, capture_output=True, text=True, timeout=60)


def test_the_update_check_prints_the_published_version(repo, remote):
    version = remote.publish()
    result = update_check(repo, remote, "rev-parse")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == version


def test_the_update_check_fetches_the_published_guide(repo, remote):
    remote.publish()
    result = update_check(repo, remote, "show")
    assert result.returncode == 0, result.stderr
    assert result.stdout == remote.file("field-guide.md")


def sync_from_source(repo, env, target: Path, tmp_path: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["sh", str(repo.root / "src" / "agents-md" / "sync.sh")],
        cwd=target,
        env={
            **env,
            "AFG_SOURCE": str(repo.root / "src" / "agents-md"),
            "AFG_REMOTE": str(tmp_path / "no-such-remote"),
        },
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_afg_source_reads_the_guide_from_a_directory_without_fetching(repo, env, target, tmp_path):
    guide = repo.root / "src" / "agents-md" / "field-guide.md"
    version = git("hash-object", str(guide), cwd=target, env=env)
    (target / "CLAUDE.md").write_text("@AGENTS.md\n")
    (target / "AGENTS.md").write_text("# Our rules\n")
    result = sync_from_source(repo, env, target, tmp_path)
    assert result.returncode == 0, result.stderr
    block = f"{START} version={version} -->\n\n{guide.read_text()}\n{END}\n"
    assert (target / "AGENTS.md").read_text() == "# Our rules\n\n" + block
    assert "appended" in result.stdout


def test_afg_source_names_a_file_missing_from_it(repo, env, target, tmp_path):
    # src/agents-md has no starter AGENTS.md; the build generates it.
    result = sync_from_source(repo, env, target, tmp_path)
    assert result.returncode == 1
    assert str(repo.root / "src" / "agents-md" / "AGENTS.md") in result.stderr
    assert not (target / "AGENTS.md").exists()
