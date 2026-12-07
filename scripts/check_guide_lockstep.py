# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Fail a pull request that changes a condensed prompt but not the guide.

src/agents-md/field-guide.md condenses the shared prompts named in
src/guide-prompts.txt. When a change touches one of them, the guide must
change too, or the PR description must carry a line of its own:

    Field guide: no change needed — <reason>

Changes to the guide alone, to unlisted prompts, or to overlay prompts pass.

    uv run scripts/check_guide_lockstep.py --base origin/main --head HEAD --body-file body.txt
    uv run scripts/check_guide_lockstep.py --changed-files files.txt --body-file body.txt

--base/--head compare the head with its merge base, as a pull request does.
--changed-files reads one path per line instead.
"""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIST = "src/guide-prompts.txt"
GUIDE = "src/agents-md/field-guide.md"
ACK = "Field guide: no change needed —"


def listed_prompts() -> list[str]:
    names = [
        line.strip()
        for line in (ROOT / LIST).read_text().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    missing = [n for n in names if not (ROOT / "src" / "prompts" / f"{n}.md").is_file()]
    if missing:
        sys.exit(f"{LIST} names prompts that don't exist in src/prompts/: {', '.join(missing)}")
    return names


def changed_files(args: argparse.Namespace) -> set[str]:
    if args.changed_files:
        return {p.strip() for p in Path(args.changed_files).read_text().splitlines() if p.strip()}
    diff = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", f"{args.base}...{args.head}"],
        cwd=ROOT, capture_output=True, text=True,
    )
    if diff.returncode:
        sys.exit(f"git diff {args.base}...{args.head} failed:\n{diff.stderr.strip()}")
    return set(diff.stdout.split("\n")) - {""}


def acknowledged(body: str) -> bool:
    for line in body.splitlines():
        line = line.strip()
        if line.startswith(ACK) and line[len(ACK):].strip():
            return True
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--base", help="the ref the pull request merges into")
    source.add_argument("--changed-files", metavar="FILE", help="a file listing changed paths, one per line")
    parser.add_argument("--head", default="HEAD", help="the pull request's head ref (default: HEAD)")
    parser.add_argument("--body-file", metavar="FILE", required=True, help="the pull request description")
    args = parser.parse_args()

    names = listed_prompts()
    changed = changed_files(args)
    prompts = sorted(f"src/prompts/{n}.md" for n in names if f"src/prompts/{n}.md" in changed)
    if not prompts:
        print("No condensed prompt changed.")
    elif GUIDE in changed:
        print(f"The guide changed along with {', '.join(prompts)}.")
    elif acknowledged(Path(args.body_file).read_text(encoding="utf-8")):
        print(f"The PR description says the guide needs no change for {', '.join(prompts)}.")
    else:
        sys.exit(
            f"These prompts changed, but {GUIDE} did not:\n"
            + "".join(f"  {p}\n" for p in prompts)
            + "The guide condenses them. Update it to match, or add this line to the"
            f" PR description:\n  {ACK} <reason>"
        )


if __name__ == "__main__":
    main()
