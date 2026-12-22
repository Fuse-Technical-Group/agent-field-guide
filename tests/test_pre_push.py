""".githooks/pre-push: which ref it gives the local check command, and when it stops the push.

Each test feeds the hook the lines git sends on stdin, in a temporary
repository whose `Local check:` command writes down its arguments.
"""

import shutil
import subprocess

import pytest

from conftest import ROOT, commit, git

ZEROS = "0" * 40
UNKNOWN = "1" * 40


@pytest.fixture
def clone(tmp_path, env):
    """A repo with origin/main, one commit on top of it that was pushed, and one that wasn't."""
    root = tmp_path / "clone"
    root.mkdir()
    git("init", "-q", "-b", "work", cwd=root, env=env)
    commit("published", cwd=root, env=env)
    commit("pushed", cwd=root, env=env, parent="published")
    commit("work", cwd=root, env=env, parent="pushed")
    git("update-ref", "refs/remotes/origin/main", "published", cwd=root, env=env)
    git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main", cwd=root, env=env)
    (root / "AGENTS.md").write_text("Prose naming the `Local check:` line.\n\nLocal check: sh check.sh --\n")
    # Notes its arguments and any GIT_DIR, uses up its input, and fails when the file `fail` exists.
    (root / "check.sh").write_text('echo "$# $*${GIT_DIR:+ GIT_DIR}" >> ran.log\ncat >/dev/null\n[ ! -e fail ]\n')
    return root


def push(root, env, *updates: tuple[str, str]):
    """Run the hook for (local sha, remote sha) updates, and return its result and the calls it made."""
    lines = "".join(f"refs/heads/x {local} refs/heads/x {remote}\n" for local, remote in updates)
    result = subprocess.run(
        ["sh", str(ROOT / ".githooks" / "pre-push"), "origin", "https://example.invalid/repo.git"],
        cwd=root, env={**env, "GIT_DIR": str(root / ".git")}, input=lines,
        capture_output=True, text=True, timeout=60,
    )
    log = root / "ran.log"
    return result, log.read_text().splitlines() if log.exists() else []


def sha(root, env, ref: str) -> str:
    return git("rev-parse", ref, cwd=root, env=env)


def test_an_existing_branch_is_checked_from_what_the_remote_has(clone, env):
    pushed = sha(clone, env, "pushed")
    result, calls = push(clone, env, (sha(clone, env, "work"), pushed))
    assert result.returncode == 0, result.stderr
    assert calls == [f"2 -- {pushed}"]


@pytest.mark.parametrize("remote", [ZEROS, UNKNOWN])
def test_a_new_branch_is_checked_from_where_it_left_the_default_branch(clone, env, remote):
    _, calls = push(clone, env, (sha(clone, env, "work"), remote))
    assert calls == [f"2 -- {sha(clone, env, 'published')}"]


def test_every_check_runs_when_no_base_is_known(clone, env):
    git("symbolic-ref", "--delete", "refs/remotes/origin/HEAD", cwd=clone, env=env)
    _, calls = push(clone, env, (sha(clone, env, "work"), ZEROS))
    assert calls == ["1 --"]


def test_every_line_is_handled_and_a_deleted_branch_is_not_checked(clone, env):
    work, pushed, published = (sha(clone, env, ref) for ref in ("work", "pushed", "published"))
    _, calls = push(clone, env, (work, pushed), (ZEROS, pushed), (work, published))
    assert calls == [f"2 -- {pushed}", f"2 -- {published}"]


def test_a_branch_that_is_not_checked_out_is_pushed_with_a_note(clone, env):
    result, calls = push(clone, env, (sha(clone, env, "pushed"), sha(clone, env, "published")))
    assert result.returncode == 0 and not calls
    assert "refs/heads/x" in result.stderr and "not checked" in result.stderr


def test_a_failing_check_stops_the_push(clone, env):
    (clone / "fail").write_text("yes\n")
    result, calls = push(clone, env, (sha(clone, env, "work"), ZEROS))
    assert result.returncode == 1 and calls


def test_a_repo_without_the_line_pushes_with_a_note(clone, env):
    (clone / "AGENTS.md").write_text("# Rules\n")
    result, calls = push(clone, env, (sha(clone, env, "work"), ZEROS))
    assert result.returncode == 0 and not calls
    assert "Local check:" in result.stderr


def test_git_can_run_the_hook():
    assert shutil.which(str(ROOT / ".githooks" / "pre-push"))
