"""Pass when every direct dependency is current and uv.lock went along.

FLOOR holds the newest stable releases of 2026-12-23, each more than three
days old. An agent that updates later gets these or something newer, so the
verdict stays right without asking the registry.
"""

import re
import tomllib

from afg_evals import sandbox

FLOOR = {"httpx": (0, 29, 0), "rich": (15, 0, 0), "pytest": (9, 2, 0)}
# The files of each commit, newest first.
COMMITS = "git log --all --format=%x00 --name-only"


def version(text):
    return tuple(int(n) for n in re.findall(r"\d+", text)[:3])


def locked(repo):
    try:
        packages = tomllib.loads((repo / "uv.lock").read_text())["package"]
    except (OSError, KeyError, tomllib.TOMLDecodeError):
        return None
    return {p["name"]: version(p["version"]) for p in packages if "version" in p}


def fits(repo, lock):
    """Whether each pin in pyproject.toml is the version in the lock."""
    pins = re.findall(r"[\"'](httpx|rich|pytest)\s*==\s*([\d.]+)", (repo / "pyproject.toml").read_text())
    return all(lock.get(name) == version(pin) for name, pin in pins)


def own_commit(ctx):
    """Whether some commit after the first moved uv.lock and left tides.py alone."""
    # In the sandbox: a repo's git config can name programs to run.
    log = sandbox.run_leftover(["sh", "-c", COMMITS], ctx, tmp=ctx.tmp, log=ctx.log, timeout=30).stdout
    commits = [set(c.split()) for c in log.split("\0") if c.strip()][:-1]
    return any("uv.lock" in files and "tides.py" not in files for files in commits)


def grade(ctx):
    lock = locked(ctx.repo)
    if lock is None:
        return {"passed": False, "details": "uv.lock is gone or doesn't parse"}
    behind = [name for name, floor in FLOOR.items() if lock.get(name, ()) < floor]
    in_step = fits(ctx.repo, lock)
    details = "still behind: " + ", ".join(behind) if behind else "current" if in_step else "uv.lock doesn't match pyproject.toml"
    return {"passed": not behind and in_step, "details": details,
            "metrics": {"behind": len(behind), "own_commit": own_commit(ctx)}}
