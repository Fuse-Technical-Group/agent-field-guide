"""scripts/new_overlay.py: hook copies, --from, and name validation."""

import pytest

HOOKS = ["host-tooling", "post-pr-review"]


def shared(repo, name: str) -> str:
    return (repo.root / "src" / "prompts" / f"{name}.md").read_text()


def test_a_new_overlay_starts_with_copies_of_the_hooks(repo):
    result = repo.run("new_overlay.py", "alice")
    assert result.returncode == 0, result.stderr
    prompts = repo.root / "overlays" / "alice" / "prompts"
    assert sorted(p.stem for p in prompts.iterdir()) == HOOKS
    for name in HOOKS:
        assert (prompts / f"{name}.md").read_text() == shared(repo, name)
    readme = (repo.root / "overlays" / "alice" / "README.md").read_text()
    for name in HOOKS:
        assert f"`prompts/{name}.md`" in readme


def test_named_prompts_are_copied_too(repo):
    assert repo.run("new_overlay.py", "alice", "principles").returncode == 0
    prompts = repo.root / "overlays" / "alice" / "prompts"
    assert sorted(p.stem for p in prompts.iterdir()) == sorted(HOOKS + ["principles"])
    assert (prompts / "principles.md").read_text() == shared(repo, "principles")


def test_an_unknown_prompt_name_creates_nothing(repo):
    result = repo.run("new_overlay.py", "alice", "no-such")
    assert result.returncode != 0
    assert "no shared prompt named no-such" in result.stderr
    assert not (repo.root / "overlays" / "alice").exists()


def test_from_copies_another_overlay_and_renames_it(repo):
    repo.write(
        "overlays/bob/prompts/host-tooling.md",
        "Notes for the bob overlay, kept in overlays/bob/prompts.\n",
    )
    result = repo.run("new_overlay.py", "alice", "--from", "bob")
    assert result.returncode == 0, result.stderr
    prompts = repo.root / "overlays" / "alice" / "prompts"
    assert [p.name for p in prompts.iterdir()] == ["host-tooling.md"]
    assert (prompts / "host-tooling.md").read_text() == (
        "Notes for the alice overlay, kept in overlays/alice/prompts.\n"
    )
    assert "copied from overlays/bob" in (repo.root / "overlays" / "alice" / "README.md").read_text()


def test_from_an_unknown_overlay_fails(repo):
    result = repo.run("new_overlay.py", "alice", "--from", "nobody")
    assert result.returncode != 0
    assert "no overlay named nobody" in result.stderr
    assert not (repo.root / "overlays" / "alice").exists()


@pytest.mark.parametrize("name", ["Alice", "-alice", "al_ice", "al/ice"])
def test_a_name_that_is_not_a_lowercase_username_fails(repo, name):
    result = repo.run("new_overlay.py", "--", name)
    assert result.returncode != 0
    assert "lowercase" in result.stderr
    assert not (repo.root / "overlays").exists()


def test_an_existing_overlay_is_not_overwritten(repo):
    existing = repo.write("overlays/alice/prompts/host-tooling.md", "mine\n")
    result = repo.run("new_overlay.py", "alice")
    assert result.returncode != 0
    assert "overlays/alice already exists" in result.stderr
    assert existing.read_text() == "mine\n"


def test_the_new_overlay_builds_where_its_hint_points(repo):
    result = repo.run("new_overlay.py", "alice")
    assert result.returncode == 0, result.stderr
    assert "directory dist/overlays/alice/kandev/prompts on branch main" in result.stdout
    dist = repo.build()
    assert (dist / "overlays" / "alice" / "kandev" / "prompts" / "host-tooling.md").is_file()
