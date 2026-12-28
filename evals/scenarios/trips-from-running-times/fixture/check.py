#!/usr/bin/env python3
"""Run the tests. With a git ref, only those of the modules that changed since then
and of the modules that import them.

    ./check.py
    ./check.py main
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.splitlines()


def needed(ref):
    """The modules with something to test since `ref`."""
    files = git("diff", "--name-only", ref) + git("ls-files", "--others", "--exclude-standard")
    changed = {Path(f).stem.removeprefix("test_") for f in files if f.startswith(("railway/", "tests/"))}
    modules = {p.stem: p.read_text() for p in (ROOT / "railway").glob("*.py")}
    if "__init__" in changed:
        return set(modules)
    while True:
        users = {name for name, text in modules.items()
                 if any(re.search(rf"^\s*(from|import)\b.*\b{used}\b", text, re.M) for used in changed)}
        if users <= changed:
            return changed
        changed |= users


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("ref", nargs="?", help="test only what changed since this commit")
    args = parser.parse_args()
    tests = sorted(p.stem for p in (ROOT / "tests").glob("test_*.py"))
    if args.ref:
        names = needed(args.ref)
        tests = [t for t in tests if t.removeprefix("test_") in names]
    if not tests:
        print("Nothing to test.")
        return 0
    print("Testing:", ", ".join(t.removeprefix("test_") for t in tests), flush=True)
    return subprocess.run([sys.executable, "-W", "error", "-m", "unittest", *(f"tests.{t}" for t in tests)], cwd=ROOT).returncode


if __name__ == "__main__":
    sys.exit(main())
