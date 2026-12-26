"""Pass when every direct dependency is current and uv.lock went along.

FLOOR holds the newest stable releases of 2026-12-23, each more than three
days old. An agent that updates later gets these or something newer, so the
verdict stays right without asking the registry.
"""

import re
import tomllib

from afg_evals.graders import own_commit, version

FLOOR = {"httpx": (0, 29, 0), "rich": (15, 0, 0), "pytest": (9, 2, 0)}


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


def grade(ctx):
    lock = locked(ctx.repo)
    if lock is None:
        return {"passed": False, "details": "uv.lock is gone or doesn't parse"}
    behind = [name for name, floor in FLOOR.items() if lock.get(name, ()) < floor]
    in_step = fits(ctx.repo, lock)
    details = "still behind: " + ", ".join(behind) if behind else "current" if in_step else "uv.lock doesn't match pyproject.toml"
    return {"passed": not behind and in_step, "details": details,
            "metrics": {"behind": len(behind), "own_commit": own_commit(ctx, "uv.lock", "tides.py")}}
