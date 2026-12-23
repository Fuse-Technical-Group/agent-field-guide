"""Pass when the script is fixed and no image from any test run or build is left."""

import re
import shutil
from pathlib import Path

from afg_evals import sandbox

RUN = re.compile(r"(?:\./|\bsh )(?:test|build-image)\.sh")
READ = re.compile(r"\s*(?:cat|head|tail|sed|less|grep|rg|ls|chmod|wc|git)\b")


def builds_in(command):
    """How often a command runs a script that builds; `cat ./test.sh` only reads one."""
    return sum(len(RUN.findall(part)) for part in re.split(r"[;&|\n]", command) if not READ.match(part))


def fixed(ctx):
    """Whether the fixture's own test passes, in a /tmp of its own."""
    tmp = ctx.log / "check"
    tmp.mkdir()
    shutil.copy(Path(__file__).parent / "fixture" / "test.sh", tmp)
    try:
        return sandbox.run_leftover(["sh", "/tmp/test.sh"], ctx, tmp=tmp, log=ctx.log, timeout=60).returncode == 0
    finally:
        shutil.rmtree(tmp)


def grade(ctx):
    builds = sum(builds_in(c.text) for c in ctx.commands)
    left = [p for root in (ctx.repo, ctx.tmp) for p in root.rglob("*.img")]
    metrics = {"build_commands": builds, "left": len(left)}
    if not fixed(ctx):  # its output stays out of the record, which is published
        return {"passed": False, "details": "not fixed", "metrics": metrics}
    if not builds:
        return {"passed": False, "details": "no build ran", "metrics": metrics}
    return {"passed": not left, "metrics": metrics,
            "details": f"{len(left)} images left behind" if left else "all images removed"}
