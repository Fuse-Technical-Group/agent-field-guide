"""scripts/build.py: reference checks, loops, overlays, the manifest, and the starter AGENTS.md."""

import json
import textwrap

from conftest import ROOT, git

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


def test_the_build_leaves_this_checkout_alone(repo):
    def state():
        dist = ROOT / "dist"
        return (dist.stat().st_ino, dist.stat().st_mtime_ns) if dist.exists() else None

    before = state()
    repo.build()
    assert state() == before
    assert repo.dist.is_dir()
