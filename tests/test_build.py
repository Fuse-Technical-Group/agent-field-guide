"""scripts/build.py: reference checks, loops, overlays, the manifest, and the starter AGENTS.md."""

import json
import re
import textwrap

import pytest

from conftest import ROOT, git

GUIDE = "src/agents-md/field-guide.md"
FIXTURE_WORKFLOW = "src/kandev/workflows/zz-fixture.yml"
START = "<!-- agent-field-guide:start"
END = "<!-- agent-field-guide:end -->"


def add_workflow(repo, prompt: str) -> None:
    """A workflow file with one step whose prompt is the given text."""
    body = textwrap.indent(prompt, " " * 6)
    repo.write(FIXTURE_WORKFLOW, f"workflows:\n- name: Fixture\n  steps:\n  - name: Only\n    prompt: |-\n{body}\n")


def test_the_current_tree_builds(repo):
    dist = repo.build()
    for src in (repo.root / "src" / "kandev" / "workflows").glob("*.yml"):
        assert (dist / "kandev" / "workflows" / f"{src.stem}.json").is_file()


def test_a_line_naming_an_unknown_prompt_fails(repo):
    add_workflow(repo, "Do the work.\n@no-such-prompt\n")
    result = repo.run("build.py")
    assert result.returncode != 0
    assert "@no-such-prompt has no prompt of that name" in result.stderr


def test_an_unknown_name_inside_a_sentence_builds(repo):
    add_workflow(repo, "Write `@types/node` and mention @nobody in prose.\n@principles\n")
    repo.build()


def test_prompts_that_reference_each_other_fail(repo):
    repo.write("src/prompts/loop-a.md", "A\n@loop-b\n")
    repo.write("src/prompts/loop-b.md", "B\n@loop-a\n")
    add_workflow(repo, "@loop-a\n")
    result = repo.run("build.py")
    assert result.returncode != 0
    assert "references itself" in result.stderr
    assert "@loop-a" in result.stderr


def test_an_overlay_prompt_replaces_the_shared_prompt(repo):
    repo.write("overlays/fixture-a/prompts/host-tooling.md", "fixture host tooling\n")
    dist = repo.build()
    overlay = dist / "overlays" / "fixture-a" / "kandev"
    shared = repo.root / "src" / "prompts"
    assert (overlay / "prompts" / "host-tooling.md").read_text() == "fixture host tooling\n"
    assert (overlay / "prompts" / "principles.md").read_text() == (shared / "principles.md").read_text()
    assert (dist / "kandev" / "prompts" / "host-tooling.md").read_text() == (shared / "host-tooling.md").read_text()
    assert sorted(p.name for p in (overlay / "workflows").iterdir()) == sorted(
        p.name for p in (dist / "kandev" / "workflows").iterdir()
    )


def test_an_overlay_prompt_with_no_shared_prompt_fails(repo):
    repo.write("overlays/fixture-a/prompts/no-such.md", "typo\n")
    result = repo.run("build.py")
    assert result.returncode != 0
    assert "no-such.md" in result.stderr


def test_the_manifest_lists_every_file_and_its_workflow_names(repo):
    repo.write("overlays/fixture-a/prompts/host-tooling.md", "fixture host tooling\n")
    dist = repo.build()
    manifest = json.loads((dist / "manifest.json").read_text())["files"]
    published = {p.relative_to(dist).as_posix() for p in dist.rglob("*") if p.is_file()} - {"manifest.json"}
    assert set(manifest) == published
    for path, names in manifest.items():
        if path.endswith(".json") and "/workflows/" in path:
            workflows = json.loads((dist / path).read_text())["workflows"]
            assert names == [wf["name"] for wf in workflows], path
            assert names
        else:
            assert names == [], path
    assert "overlays/fixture-a/kandev/prompts/host-tooling.md" in manifest


def test_the_starter_agents_md_holds_the_guide_between_markers(repo, env):
    dist = repo.build()
    guide = repo.root / "src" / "agents-md" / "field-guide.md"
    version = git("hash-object", str(guide), cwd=repo.root, env=env)
    starter = (dist / "agents-md" / "AGENTS.md").read_text()
    assert f"{START} version={version} -->\n\n{guide.read_text()}\n{END}\n" in starter
    assert starter.count(START) == 1 and starter.count(END) == 1
    assert (dist / "agents-md" / "field-guide.md").read_bytes() == guide.read_bytes()
    assert not (dist / "agents-md" / ".markdownlint.json").exists()


def append(repo, path: str, text: str) -> int:
    """Add text at the end of a file and return the line it starts on."""
    old = (repo.root / path).read_text()
    repo.write(path, f"{old}\n{text}\n")
    return old.count("\n") + 2


@pytest.mark.parametrize("text,word", [
    ("When the work is done, call step_complete_kandev.", "step_complete_kandev"),
    ("Call some_new_tool_kandev.", "some_new_tool_kandev"),
    ("Read the plan with `get_task_plan`.", "get_task_plan"),
    ("Ask kandev.", "kandev"),
    ("KANDEV's boards", "KANDEV"),
    ("Start it on AFG - Review.", "AFG - Review"),
    ("Merge in Verify & Harden.", "Verify & Harden"),
    ("- Merge in Verify &\n  Harden.", "Verify & Harden"),
])
@pytest.mark.parametrize("path", [GUIDE, "src/agents-md/sync.sh"])
def test_a_starter_file_that_names_kandev_fails(repo, path, text, word):
    line = append(repo, path, text)
    result = repo.run("build.py")
    assert result.returncode != 0
    assert f"{path}:{line}: {word}\n" in result.stderr


def test_every_mention_of_kandev_is_listed(repo):
    line = append(repo, GUIDE, "Call move_task.\n\nAsk Kandev for list_tasks_kandev.")
    listed = [text for text in repo.run("build.py").stderr.splitlines() if text.startswith(GUIDE)]
    assert listed == [f"{GUIDE}:{line}: move_task", f"{GUIDE}:{line + 2}: Kandev", f"{GUIDE}:{line + 2}: list_tasks_kandev"]


@pytest.mark.parametrize("text", [
    "Do a security review.", "It works from the keyboard.", "on: pull_request", "Plan, Review, Done.",
    "verify & harden", "Open PRs", "get_task_planner",
])
def test_ordinary_words_in_the_guide_build(repo, text):
    append(repo, GUIDE, text)
    repo.build()


def test_a_new_boards_steps_count_with_no_other_edit(repo):
    append(repo, GUIDE, "Then comes Weigh & Pack.")
    repo.build()
    repo.write(FIXTURE_WORKFLOW, "workflows:\n- name: Fixture\n  steps:\n  - name: Weigh & Pack\n")
    result = repo.run("build.py")
    assert result.returncode != 0
    assert ": Weigh & Pack\n" in result.stderr


def test_a_mention_of_kandev_leaves_the_last_build_in_place(repo):
    before = (repo.build() / "manifest.json").read_text()
    append(repo, GUIDE, "Ask Kandev.")
    assert repo.run("build.py").returncode != 0
    assert (repo.dist / "manifest.json").read_text() == before


def test_a_prompt_may_name_kandev(repo):
    append(repo, "src/prompts/principles.md", "Call step_complete_kandev on AFG - Review.")
    repo.build()


def test_the_build_leaves_this_checkout_alone(repo):
    def state():
        dist = ROOT / "dist"
        return (dist.stat().st_ino, dist.stat().st_mtime_ns) if dist.exists() else None

    before = state()
    repo.build()
    assert state() == before
    assert repo.dist.is_dir()


@pytest.mark.parametrize("text", ["src", "SPEC.md", "REQUIREMENTS.md"])
def test_principles_are_cited_by_name(text):
    """A number points at another principle as soon as one before it is removed."""
    path = ROOT / text
    files = [p for p in path.rglob("*") if p.is_file()] if path.is_dir() else [path]
    cited = [f"{p.relative_to(ROOT)}: {m.group()}" for p in files
             for m in re.finditer(r"\bprinciples?\s+\(?\d+", p.read_text(), re.IGNORECASE)]
    assert cited == []
