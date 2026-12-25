"""Run this repo's checks, or only those that a change needs.

    uv run scripts/check.py                       # every check
    uv run scripts/check.py origin/main           # the checks that the files changed since then need
    uv run scripts/check.py --list origin/main    # name those checks as JSON, and run none
    uv run scripts/check.py --only tests          # one check, as each CI job runs it

The pre-push hook and CI ask this command what a change needs, so INPUTS is
the only map from files to checks. Changed files are counted from the merge
base of the ref and HEAD, and include uncommitted and new files.

The ref only selects. published-paths and guide-lockstep compare with the
branch the change merges into: origin's default branch, or --base.
"""

import argparse
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# What each check reads, written like the path filters of a GitHub workflow.
INPUTS = {
    "agents-md": ["AGENTS.md", "CLAUDE.md", "src/agents-md/**"],
    "markdown": ["**/*.md", "**/.markdownlint.json", "**/.markdownlint-cli2.jsonc"],
    # CI runs this one in .github/workflows/governance-lint.yml, on the same paths.
    "governance-lint": [
        "**/REQUIREMENTS.md",
        "**/SPEC.md",
        "**/ROADMAP.md",
        "**/README.md",
        "CHANGELOG.md",
        ".markdownlint.json",
        ".markdownlint-cli2.jsonc",
        "tools/governance-lint.sh",
        ".github/workflows/governance-lint.yml",
    ],
    "governance-lint-tests": ["tools/governance-lint.sh", "tools/governance-lint.test.sh"],
    "dist": ["src/agents-md/**", "src/kandev/**", "src/prompts/**", "overlays/**", "dist/**", "scripts/build.py"],
    # Reads the committed manifest. The dist check fails when that is stale.
    "published-paths": ["dist/manifest.json", "src/retired.txt", "scripts/check_published_paths.py"],
    "guide-lockstep": [
        "src/prompts/**",
        "src/guide-prompts.txt",
        "src/guide-map.yml",
        "src/agents-md/field-guide.md",
        "scripts/check_guide_lockstep.py",
    ],
    "tests": [
        "src/**",
        "scripts/**",
        "tests/**",
        "evals/*.py",
        "evals/baselines.json",
        "evals/COVERAGE.md",
        "evals/not-testable.yaml",
        "evals/to-do.yaml",
        "evals/records/**",
        "evals/afg_evals/**",
        "evals/scenarios/**",
        "dist/agents-md/**",
        ".githooks/**",
    ],
}
# A change to one of these selects every check.
EVERY_CHECK = [".github/workflows/**", "scripts/check.py", "uv.lock", "pyproject.toml"]

Result = tuple[bool, str]  # passed, and what to print


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def merge_base(ref: str) -> str:
    found = git("merge-base", ref, "HEAD")
    if found.returncode:
        sys.exit(f"git can't find where HEAD left {ref}. Fetch it with its history.\n{found.stderr.strip()}")
    return found.stdout.strip()


def target(base: str | None) -> str:
    """The commit where this change left the branch it merges into."""
    if not base:
        default = git("symbolic-ref", "--quiet", "refs/remotes/origin/HEAD")
        if default.returncode:
            sys.exit("git doesn't know origin's default branch. Pass --base <ref>, or run: git remote set-head origin --auto")
        base = default.stdout.strip()
    return merge_base(base)


def select(ref: str) -> list[str]:
    since = merge_base(ref)

    def changed(patterns: list[str]) -> bool:
        paths = [f":(glob){pattern}" for pattern in patterns]
        listings = [
            git("diff", "--name-only", since, "--", *paths),
            git("ls-files", "--others", "--exclude-standard", "--", *paths),
        ]
        for listing in listings:
            if listing.returncode:
                sys.exit(listing.stderr.strip())
        return any(listing.stdout for listing in listings)

    if changed(EVERY_CHECK):
        return list(INPUTS)
    return [name for name, patterns in INPUTS.items() if changed(patterns)]


def command(*args: str) -> Result:
    done = subprocess.run(
        args, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    return done.returncode == 0, done.stdout


def agents_md() -> Result:
    """Regenerate the field guide block in a copy, and compare."""
    names = ("AGENTS.md", "CLAUDE.md")
    old = {name: (ROOT / name).read_text() if (ROOT / name).exists() else "" for name in names}
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in old.items():
            if text:
                # sync.sh skips a block whose version= is current. Blank it, so a hand edit in the block shows too.
                (Path(tmp) / name).write_text(re.sub(r"(?m)^(<!-- agent-field-guide:start version=)[0-9a-f]*", r"\1", text))
        synced = subprocess.run(
            ["sh", str(ROOT / "src/agents-md/sync.sh")], cwd=tmp, capture_output=True, text=True,
            env={**os.environ, "AFG_SOURCE": str(ROOT / "src/agents-md")},
        )
        if synced.returncode:
            return False, synced.stderr
        diff = [
            line for name in names for line in difflib.unified_diff(
                old[name].splitlines(True), (Path(tmp) / name).read_text().splitlines(True), name, f"{name} (regenerated)")
        ]
    if diff:
        return False, "".join(diff) + (
            "AGENTS.md is out of date with src/agents-md. Run this and commit the result:\n"
            "  AFG_SOURCE=src/agents-md sh src/agents-md/sync.sh\n"
        )
    return True, ""


def markdown() -> Result:
    if not shutil.which("markdownlint-cli2"):
        return False, "markdownlint-cli2 is not on PATH. Install it, for example with: brew install markdownlint-cli2\n"
    return command("markdownlint-cli2", "**/*.md")


def dist() -> Result:
    built, output = command(sys.executable, "scripts/build.py")
    if not built:
        return False, output
    stale = git("status", "--porcelain", "--", "dist/")
    if stale.returncode or stale.stdout:
        return False, f"{stale.stderr}{stale.stdout}The committed dist/ doesn't match src/ and overlays/. It is rebuilt now: commit it.\n"
    return True, output


def runners(base: str | None) -> dict:
    def compare(script: str) -> Result:
        return command(sys.executable, f"scripts/{script}", "--base", base)

    return {
        "agents-md": agents_md,
        "markdown": markdown,
        "governance-lint": lambda: command("sh", "tools/governance-lint.sh"),
        "governance-lint-tests": lambda: command("sh", "tools/governance-lint.test.sh"),
        "dist": dist,
        "published-paths": lambda: compare("check_published_paths.py"),
        "guide-lockstep": lambda: compare("check_guide_lockstep.py"),
        "tests": lambda: command(sys.executable, "-m", "pytest", "-q", "-n", "auto", "--maxprocesses", "8"),
    }


def run(names: list[str], base: str | None) -> list[str]:
    """Run the checks, print each one's output, and return those that failed."""
    if {"published-paths", "guide-lockstep"} & set(names):
        base = target(base)
    checks = runners(base)
    failed = set()

    def report(name: str, result: Result) -> None:
        passed, output = result
        if not passed:
            failed.add(name)
        print(f"== {name}: {'passed' if passed else 'FAILED'}\n{output}", flush=True)

    # The build empties dist/ and writes it again, so nothing that reads dist/ runs beside it.
    if "dist" in names:
        report("dist", checks["dist"]())
    with ThreadPoolExecutor() as pool:
        running = {pool.submit(checks[name]): name for name in names if name != "dist"}
        for done in as_completed(running):
            report(running[done], done.result())
    return [name for name in names if name in failed]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("ref", nargs="?", help="run only the checks that the files changed since this ref need")
    parser.add_argument("--base", help="the ref the change merges into (default: origin's default branch)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--list", action="store_true", help="print the names of the checks as JSON, and run none")
    mode.add_argument("--only", choices=INPUTS, metavar="CHECK", help=f"run one check: {', '.join(INPUTS)}")
    args = parser.parse_args()
    if args.only and args.ref:
        parser.error("--only runs its check whatever changed; leave out the ref")

    names = [args.only] if args.only else select(args.ref) if args.ref else list(INPUTS)
    if args.list:
        print(json.dumps(names))
        return
    if failed := run(names, args.base):
        print(f"FAILED: {', '.join(failed)}")
        sys.exit(1)
    print(f"Passed: {', '.join(names) or 'nothing to check'}")


if __name__ == "__main__":
    main()
