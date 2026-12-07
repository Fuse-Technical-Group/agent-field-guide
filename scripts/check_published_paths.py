"""Fail a pull request that removes a published path or workflow name.

Consumers sync the files under dist/ on main, and Kandev identifies a synced
workflow by its file path and name, so a rename or removal duplicates or
orphans boards for every consumer. This compares dist/manifest.json in the
working tree with the one on the pull request's base. Every path and
workflow name in the base manifest must still be in the new one, unless
src/retired.txt lists it. A line ending in / there retires every path under
it.

    uv run scripts/check_published_paths.py --base origin/main

Run scripts/build.py first. A base with no dist/manifest.json, such as the
commit before the first build was committed, has nothing to compare and
passes. A base git can't find fails, so a shallow checkout can't switch the
check off.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = "dist/manifest.json"
RETIRED = ROOT / "src" / "retired.txt"


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def base_manifest(base: str) -> dict | None:
    if git("rev-parse", "--verify", "--quiet", f"{base}^{{tree}}").returncode:
        sys.exit(f"git can't find the base {base}. Fetch it first (CI checks out with fetch-depth: 0).")
    if git("cat-file", "-e", f"{base}:{MANIFEST}").returncode:
        return None
    return json.loads(git("show", f"{base}:{MANIFEST}").stdout)


def removals(new: dict, old: dict) -> list[str]:
    retired = set()
    if RETIRED.exists():
        retired = {l.strip() for l in RETIRED.read_text().splitlines() if l.strip() and not l.startswith("#")}
    broken = []
    for path, names in old.get("files", {}).items():
        if path not in new["files"]:
            if path not in retired and not any(r.endswith("/") and path.startswith(r) for r in retired):
                broken.append(f"path removed: {path}")
            continue
        for name in names:
            if name not in new["files"][path] and name not in retired:
                broken.append(f"workflow name removed from {path}: {name}")
    return broken


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", required=True, help="the ref the pull request merges into")
    base = parser.parse_args().base

    current = ROOT / MANIFEST
    if not current.is_file():
        sys.exit(f"{MANIFEST} is missing; run uv run scripts/build.py first")
    old = base_manifest(base)
    if old is None:
        print(f"{base} has no {MANIFEST}; nothing to compare.")
        return
    broken = removals(json.loads(current.read_text()), old)
    if broken:
        sys.exit("\n".join(broken + [
            "Consumers sync these. Restore them, or list each retired path or name in src/retired.txt (a path ending in / retires everything under it)."
        ]))
    print(f"Every path and workflow name published on {base} is still published or retired.")


if __name__ == "__main__":
    main()
