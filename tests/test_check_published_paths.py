"""scripts/check_published_paths.py: the retired-path guard that runs on pull requests.

Each test builds the temporary repo and records it as a git tree, which
stands in for the pull request's base: `git show <tree>:dist/manifest.json`
reads it the same way as a commit, and writing a tree needs no git
identity. The test then changes the sources, rebuilds, and checks the new
dist/manifest.json against that base.
"""

import pytest

from conftest import git


@pytest.fixture
def snapshot(repo, env, tmp_path):
    """Return a function that records the copy's current files as a git tree."""
    git("init", "-q", cwd=repo.root, env=env)
    index = {**env, "GIT_INDEX_FILE": str(tmp_path / "index")}

    def take() -> str:
        git("add", "-A", cwd=repo.root, env=index)
        return git("write-tree", cwd=repo.root, env=index)

    return take


def check(repo, base: str):
    return repo.run("check_published_paths.py", "--base", base)


def retire(repo, *lines: str) -> None:
    retired = repo.root / "src" / "retired.txt"
    retired.write_text(retired.read_text() + "".join(f"{line}\n" for line in lines))


TRIAGE = "src/kandev/workflows/triage.yml"


def test_an_unchanged_build_passes(repo, snapshot):
    repo.build()
    result = check(repo, snapshot())
    assert result.returncode == 0, result.stderr


def test_removing_a_published_path_fails(repo, snapshot):
    repo.build()
    base = snapshot()
    (repo.root / TRIAGE).unlink()
    repo.build()
    result = check(repo, base)
    assert result.returncode != 0
    assert "path removed: kandev/workflows/triage.json" in result.stderr
    assert "src/retired.txt" in result.stderr


def test_a_path_listed_in_retired_txt_may_be_removed(repo, snapshot):
    repo.build()
    base = snapshot()
    (repo.root / TRIAGE).unlink()
    retire(repo, "kandev/workflows/triage.json", "AFG - Triage")
    repo.build()
    result = check(repo, base)
    assert result.returncode == 0, result.stderr


def test_a_retired_prefix_covers_every_path_under_it(repo, snapshot):
    repo.write("overlays/fixture-a/prompts/host-tooling.md", "Fixture host tooling.\n")
    repo.build()
    base = snapshot()
    (repo.root / "overlays" / "fixture-a" / "prompts" / "host-tooling.md").unlink()
    (repo.root / "overlays" / "fixture-a" / "prompts").rmdir()
    (repo.root / "overlays" / "fixture-a").rmdir()
    repo.build()
    result = check(repo, base)
    assert result.returncode != 0
    assert "path removed: overlays/fixture-a/kandev/prompts/host-tooling.md" in result.stderr
    retire(repo, "overlays/fixture-a/")
    result = check(repo, base)
    assert result.returncode == 0, result.stderr


def test_renaming_a_published_workflow_fails(repo, snapshot):
    repo.build()
    base = snapshot()
    src = repo.root / TRIAGE
    src.write_text(src.read_text().replace("- name: AFG - Triage\n", "- name: AFG - Intake\n", 1))
    repo.build()
    result = check(repo, base)
    assert result.returncode != 0
    assert "workflow name removed from kandev/workflows/triage.json: AFG - Triage" in result.stderr


def test_a_base_without_a_manifest_is_skipped(repo, snapshot):
    base = snapshot()  # before any build: the base has no dist/
    repo.build()
    result = check(repo, base)
    assert result.returncode == 0, result.stderr
    assert "nothing to compare" in result.stdout


def test_an_unknown_base_fails(repo, snapshot):
    snapshot()
    repo.build()
    result = check(repo, "origin/no-such-branch")
    assert result.returncode != 0
    assert "origin/no-such-branch" in result.stderr


def test_a_missing_build_fails(repo, snapshot):
    result = check(repo, snapshot())
    assert result.returncode != 0
    assert "scripts/build.py" in result.stderr
