"""scripts/check.py: which checks a change selects, and how the selected checks run.

Each test works in a temporary copy of the repo whose build is committed and
is also origin's default branch. `--list` shows the selection without running
anything. The tests that run checks put a stand-in markdownlint-cli2 on PATH.
"""

import json
import os

import pytest

from conftest import commit, git

EVERYTHING = {
    "agents-md", "markdown", "governance-lint", "governance-lint-tests",
    "dist", "published-paths", "guide-lockstep", "tests",
}


@pytest.fixture
def checkout(repo, env):
    repo.build()
    git("init", "-q", "-b", "main", cwd=repo.root, env=env)
    save(repo)
    git("update-ref", "refs/remotes/origin/main", "main", cwd=repo.root, env=env)
    git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main", cwd=repo.root, env=env)
    return repo


def save(repo, branch: str = "main", parent: str | None = None) -> None:
    """Commit the copy's current files to a branch."""
    git("add", "-A", cwd=repo.root, env=repo.env)
    tree = git("write-tree", cwd=repo.root, env=repo.env)
    commit(branch, f"M 040000 {tree} ", cwd=repo.root, env=repo.env, parent=parent)


def edit(repo, path: str, old: str = "", new: str = "\n") -> None:
    """Replace old with new in a file, or append new to it, starting the file if it isn't there."""
    file = repo.root / path
    text = file.read_text() if file.exists() else ""
    assert old in text
    repo.write(path, text.replace(old, new, 1) if old else text + new)


def selected(repo, *args: str) -> set[str]:
    result = repo.run("check.py", "--list", *args)
    assert result.returncode == 0, result.stderr
    assert result.stdout.count("\n") == 1  # CI reads one line
    return set(json.loads(result.stdout))


def lint_stub(repo, tmp_path, code: int) -> dict[str, str]:
    """An environment whose markdownlint-cli2 exits with this code."""
    stub = tmp_path / "bin" / "markdownlint-cli2"
    stub.parent.mkdir()
    stub.write_text(f"#!/bin/sh\necho linted\nexit {code}\n")
    stub.chmod(0o755)
    return {"PATH": f"{stub.parent}{os.pathsep}{repo.env['PATH']}"}


@pytest.mark.parametrize("path,checks", [
    ("README.md", {"markdown", "governance-lint"}),
    ("evals/README.md", {"markdown", "governance-lint"}),
    ("CHANGELOG.md", {"markdown", "governance-lint"}),
    ("LICENSE", set()),
    ("AGENTS.md", {"agents-md", "markdown"}),
    ("tools/governance-lint.sh", {"governance-lint", "governance-lint-tests"}),
    ("tools/governance-lint.test.sh", {"governance-lint-tests"}),
    ("src/prompts/principles.md", {"markdown", "dist", "guide-lockstep", "tests"}),
    ("src/agents-md/field-guide.md", {"agents-md", "markdown", "dist", "guide-lockstep", "tests"}),
    ("src/kandev/workflows/triage.yml", {"dist", "tests"}),
    ("src/kandev/tools.txt", {"dist", "tests"}),
    ("src/guide-map.yml", {"guide-lockstep", "tests"}),
    ("src/retired.txt", {"published-paths", "tests"}),
    ("dist/manifest.json", {"dist", "published-paths"}),
    ("scripts/build.py", {"dist", "tests"}),
    ("evals/run.py", {"tests"}),
    ("evals/to-do.yaml", {"tests"}),
    ("evals/records/20261221T210622Z.json", {"tests"}),
    (".github/workflows/build.yml", EVERYTHING),
    ("scripts/check.py", EVERYTHING),
    ("uv.lock", EVERYTHING),
])
def test_a_change_selects_the_checks_that_read_the_file(checkout, path, checks):
    edit(checkout, path)
    assert selected(checkout, "origin/main") == checks


def test_nothing_changed_selects_nothing(checkout):
    assert selected(checkout, "origin/main") == set()


def test_no_ref_selects_everything(checkout):
    assert selected(checkout) == EVERYTHING


def test_a_deleted_file_counts_as_changed(checkout):
    (checkout.root / "src" / "retired.txt").unlink()
    assert selected(checkout, "origin/main") == {"published-paths", "tests"}


def test_a_moved_file_counts_at_its_old_path(checkout):
    (checkout.root / "tools" / "governance-lint.test.sh").rename(checkout.root / "moved.txt")
    save(checkout, parent="main")
    assert selected(checkout, "origin/main") == {"governance-lint-tests"}


def test_a_new_file_counts_before_it_is_added(checkout):
    checkout.write("docs/new page.md", "# New\n")
    assert selected(checkout, "origin/main") == {"markdown"}


def test_commits_on_the_target_since_the_fork_select_nothing(checkout):
    edit(checkout, "uv.lock")
    save(checkout, "target", parent="main")
    git("reset", "-q", "--hard", "main", cwd=checkout.root, env=checkout.env)
    edit(checkout, "README.md")
    assert selected(checkout, "target") == {"markdown", "governance-lint"}


@pytest.mark.parametrize("args", [["--list", "no-such-ref"], ["no-such-ref"]])
def test_a_ref_git_cannot_find_fails(checkout, args):
    result = checkout.run("check.py", *args)
    assert result.returncode != 0
    assert "no-such-ref" in result.stderr and not result.stdout


def test_a_hand_edit_in_the_guide_block_fails_and_the_file_is_left_alone(checkout):
    assert checkout.run("check.py", "--only", "agents-md").returncode == 0
    edit(checkout, "AGENTS.md", "- **Secrets.**", "- **Secret.**")
    before = (checkout.root / "AGENTS.md").read_bytes()
    result = checkout.run("check.py", "--only", "agents-md")
    assert result.returncode != 0
    assert "+- **Secrets.**" in result.stdout and "sync.sh" in result.stdout
    assert (checkout.root / "AGENTS.md").read_bytes() == before


def test_a_stale_build_fails(checkout):
    assert checkout.run("check.py", "--only", "dist").returncode == 0
    edit(checkout, "src/prompts/principles.md")
    result = checkout.run("check.py", "--only", "dist")
    assert result.returncode != 0
    assert "dist/kandev/prompts/principles.md" in result.stdout


def test_a_path_renamed_before_it_was_published_passes(checkout):
    prompts = checkout.root / "src" / "prompts"
    checkout.write("src/prompts/first-name.md", "New.\n")
    checkout.build()
    save(checkout, parent="main")
    save(checkout, "pushed", parent="main")
    (prompts / "first-name.md").rename(prompts / "second-name.md")
    checkout.build()
    save(checkout, parent="main")
    assert "published-paths" in selected(checkout, "pushed")
    result = checkout.run("check.py", "--only", "published-paths")
    assert result.returncode == 0, result.stdout


def test_a_removed_published_path_fails_against_the_default_branch_or_the_base_it_is_given(checkout):
    (checkout.root / "src" / "kandev" / "workflows" / "triage.yml").unlink()
    checkout.build()
    save(checkout, parent="main")
    before_merge = checkout.run("check.py", "--only", "published-paths")
    git("update-ref", "refs/remotes/origin/main", "main", cwd=checkout.root, env=checkout.env)
    after_merge = checkout.run("check.py", "--only", "published-paths", "--base", "main^")
    for result in (before_merge, after_merge):
        assert result.returncode != 0
        assert "path removed: kandev/workflows/triage.json" in result.stdout


def test_a_failing_check_fails_the_run_and_the_others_still_report(checkout, tmp_path):
    edit(checkout, "README.md")
    edit(checkout, "AGENTS.md")
    result = checkout.run("check.py", "origin/main", env=lint_stub(checkout, tmp_path, 1))
    assert result.returncode != 0
    assert "linted" in result.stdout
    assert "FAILED: markdown, governance-lint" in result.stdout
    assert "agents-md: passed" in result.stdout


def test_a_run_with_a_ref_passes_when_its_checks_do(checkout, tmp_path):
    edit(checkout, "README.md")
    result = checkout.run("check.py", "origin/main", env=lint_stub(checkout, tmp_path, 0))
    assert result.returncode == 0, result.stdout
    assert "markdown: passed" in result.stdout and "tests" not in result.stdout


def test_a_missing_linter_fails_and_is_named(checkout, tmp_path):
    result = checkout.run("check.py", "--only", "markdown", env={"PATH": "/usr/bin:/bin"})
    assert result.returncode != 0
    assert "markdownlint-cli2" in result.stdout
