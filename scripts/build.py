"""Build the published files from src/ and overlays/.

Kandev Workflow Sync reads the workflows and Kandev Prompt Sync reads the
prompts; Kandev expands each @name reference in a step prompt at run time.
The build checks references rather than expanding them: a line that is
only @name must name a prompt, prompts must not reference each other in a
loop, and the workflows are converted to JSON. Writes:

- dist/kandev/workflows/*.json and dist/kandev/prompts/: the shared build
- dist/overlays/<name>/kandev/...: the same workflows, with the prompts of
  overlays/<name>/prompts/ replacing the shared prompts of the same name
- dist/agents-md/: src/agents-md plus the generated starter AGENTS.md
- dist/manifest.json: every published file and the workflow names it defines

    uv run scripts/build.py
    uv run scripts/build.py --overlay ../somewhere   # preview an outside overlay as the shared build

An overlay prompt with no shared counterpart fails the build, so a typo
can't silently drop it.

A preview writes dist/ like any build, so run the plain build again
before committing.

dist/ is committed on main, where consumers sync it. Run this after
changing src/ or overlays/ and commit dist/ in the same pull request. The local check
(scripts/check.py) and CI run it and fail when dist/ differs.
"""

import hashlib
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PROMPTS = ROOT / "src" / "prompts"
WORKFLOWS = ROOT / "src" / "kandev" / "workflows"
DIST = ROOT / "dist"
OVERLAYS = ROOT / "overlays"
OVERLAY_NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")
AGENTS_MD = ROOT / "src" / "agents-md"
REF_LINE = re.compile(r"^(?P<indent>[ \t]*)@(?P<name>[a-z0-9][a-z0-9-]*)[ \t]*$")


STARTER_INTRO = """# Agent guidance

Add rules for this repo above or below the field guide block. Everything
between its markers is replaced when the guide updates.
"""


def blob_sha(data: bytes) -> str:
    """The git blob id of data, which the GitHub contents API reports as sha."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def starter(guide: bytes) -> str:
    """AGENTS.md as sync.sh would write it: the guide inside its markers."""
    return (
        f"{STARTER_INTRO}\n<!-- agent-field-guide:start version={blob_sha(guide)} -->\n\n"
        f"{guide.decode()}\n<!-- agent-field-guide:end -->\n"
    )


def prompt_files(overlay: Path | None) -> dict[str, Path]:
    files = {p.stem: p for p in sorted(PROMPTS.glob("*.md"))}
    if overlay:
        extra = sorted((overlay / "prompts").glob("*.md"))
        unknown = [p.name for p in extra if p.stem not in files]
        if unknown:
            sys.exit(f"overlay prompts with no shared prompt to replace: {', '.join(unknown)}")
        files.update({p.stem: p for p in extra})
    return files


def load_prompts(overlay: Path | None) -> dict[str, str]:
    return {name: p.read_text().rstrip("\n") for name, p in prompt_files(overlay).items()}


def references(text: str, prompts: dict[str, str], where: str) -> list[str]:
    """The prompts text references; a line holding only an unknown @name fails."""
    names = []
    for line in text.split("\n"):
        m = REF_LINE.match(line)
        if m and m["name"] not in prompts:
            sys.exit(f"{where}: @{m['name']} has no prompt of that name")
    for name in prompts:
        if re.search(rf"(?<![\w@])@{re.escape(name)}(?![\w-])", text):
            names.append(name)
    return names


def check(text: str, prompts: dict[str, str], where: str, stack: tuple[str, ...] = ()) -> None:
    for name in references(text, prompts, where):
        if name in stack:
            sys.exit(f"{where}: @{name} references itself through {' -> '.join(stack)}")
        check(prompts[name], prompts, f"{where} -> @{name}", (*stack, name))


def build_kandev(out: Path, overlay: Path | None) -> dict[Path, str]:
    """Write out/workflows/*.json and out/prompts/ and return the workflow files."""
    prompts = load_prompts(overlay)
    files = {}
    for src in sorted(WORKFLOWS.glob("*.yml")):
        doc = yaml.safe_load(src.read_text())
        for wf in doc.get("workflows", []):
            for step in wf.get("steps", []):
                if step.get("prompt"):
                    where = f"{overlay or 'shared'}: {src.name}: {wf['name']} / {step['name']}"
                    check(step["prompt"], prompts, where)
        files[out / "workflows" / f"{src.stem}.json"] = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    (out / "workflows").mkdir(parents=True)
    for p, text in files.items():
        p.write_text(text)
    (out / "prompts").mkdir(parents=True)
    for name, src in prompt_files(overlay).items():
        shutil.copy(src, out / "prompts" / f"{name}.md")
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description="Build dist/ from src/ and overlays/.")
    parser.add_argument("--overlay", type=Path, help="preview: apply this directory's prompts/ to the shared build")
    preview = parser.parse_args().overlay
    if preview and not (preview / "prompts").is_dir():
        sys.exit(f"{preview}/prompts is not a directory")
    overlays = sorted(d for d in OVERLAYS.iterdir() if d.is_dir()) if OVERLAYS.is_dir() else []
    for d in overlays:
        if not OVERLAY_NAME.match(d.name) or not (d / "prompts").is_dir():
            sys.exit(f"overlays/{d.name}: needs a lowercase-hyphenated name and a prompts/ directory")

    shutil.rmtree(DIST, ignore_errors=True)
    files = build_kandev(DIST / "kandev", preview)
    for d in overlays:
        files |= build_kandev(DIST / "overlays" / d.name / "kandev", d)
    shutil.copytree(AGENTS_MD, DIST / "agents-md", ignore=shutil.ignore_patterns(".*"))
    (DIST / "agents-md" / "AGENTS.md").write_text(starter((AGENTS_MD / "field-guide.md").read_bytes()))

    manifest = {
        p.relative_to(DIST).as_posix(): [wf["name"] for wf in json.loads(text)["workflows"]]
        for p, text in sorted(files.items())
    }
    for p in sorted(DIST.rglob("*")):
        key = p.relative_to(DIST).as_posix()
        if p.is_file() and key not in manifest:
            manifest[key] = []
    (DIST / "manifest.json").write_text(json.dumps({"files": manifest}, indent=2) + "\n")
    names = ", ".join(d.name for d in overlays) or "none"
    print(f"wrote the shared build, overlays ({names}), and the agents-md starter to dist/")


if __name__ == "__main__":
    main()
