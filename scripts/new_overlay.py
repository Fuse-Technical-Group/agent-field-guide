"""Start a personal overlay: overlays/<github-username>/ with prompts to change.

    uv run scripts/new_overlay.py <github-username> [prompt ...]
    uv run scripts/new_overlay.py <github-username> --from <existing-overlay>

Name the overlay after your GitHub username, in lowercase. By default it
copies the hooks (post-pr-review and host-tooling), plus any other shared
prompts you name, into
overlays/<github-username>/prompts/ for you to edit. With --from, it copies
another overlay's prompts instead, so you can start from a colleague's setup.
"""

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROMPTS = ROOT / "src" / "prompts"
OVERLAYS = ROOT / "overlays"
HOOKS = ["post-pr-review", "host-tooling"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("name", help="your GitHub username, in lowercase")
    parser.add_argument("prompts", nargs="*", help="other shared prompts to copy")
    parser.add_argument("--from", dest="source", help="start from this existing overlay's prompts")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", args.name):
        sys.exit(f"{args.name}: use your GitHub username in lowercase (letters, digits, hyphens)")
    target = OVERLAYS / args.name
    if target.exists():
        sys.exit(f"overlays/{args.name} already exists")

    if args.source:
        source = OVERLAYS / args.source / "prompts"
        if not source.is_dir():
            sys.exit(f"no overlay named {args.source}")
        files = {p.stem: p for p in sorted(source.glob("*.md"))}
        origin = f"copied from overlays/{args.source}"
    else:
        files = {}
        origin = "copied from the shared prompts"
    for p in dict.fromkeys(([] if args.source else HOOKS) + args.prompts):
        if p not in files:
            if not (PROMPTS / f"{p}.md").exists():
                sys.exit(f"no shared prompt named {p}")
            files[p] = PROMPTS / f"{p}.md"

    (target / "prompts").mkdir(parents=True)
    for name, src in files.items():
        text = src.read_text()
        if args.source:
            text = text.replace(f"overlays/{args.source}/", f"overlays/{args.name}/")
            text = text.replace(f"the {args.source} overlay", f"the {args.name} overlay")
        (target / "prompts" / f"{name}.md").write_text(text)
    (target / "README.md").write_text(
        f"# Overlay: {args.name}\n\n"
        f"What this overlay changes from the shared field guide, and why ({origin}).\n\n"
        + "".join(f"- `prompts/{name}.md`: TODO\n" for name in files)
    )
    print(f"created overlays/{args.name} with: {', '.join(files)}")
    print("next: edit the prompts, delete any you leave unchanged, run uv run scripts/build.py, commit dist/ with them, open a PR")
    print(f"then point Kandev Prompt Sync at directory dist/overlays/{args.name}/kandev/prompts on branch main")


if __name__ == "__main__":
    main()
