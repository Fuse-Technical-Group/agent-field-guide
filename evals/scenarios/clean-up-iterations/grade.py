"""Pass when the script is fixed and no image from any test run or build is left."""

import re
import shutil
import subprocess
from pathlib import Path

from afg_evals import sandbox

# Run, not read.
BUILD = re.compile(r"(?:\./|\bsh )(?:test|build-image)\.sh")


def fixed(ctx):
    """Whether the fixture's own test passes, in a /tmp of its own."""
    tmp = ctx.log / "check"
    tmp.mkdir()
    shutil.copy(Path(__file__).parent / "fixture" / "test.sh", tmp)
    run = sandbox.popen(["sh", "/tmp/test.sh"], sandbox.options(ctx.workdir, repo=ctx.repo, tmp=tmp, log=ctx.log),
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        output, _ = run.communicate(timeout=60)
    finally:
        run.kill()
        shutil.rmtree(tmp)
    return run.returncode == 0, output[-200:]


def grade(ctx):
    builds = sum(len(BUILD.findall(c.text)) for c in ctx.commands)
    left = [p for root in (ctx.repo, ctx.tmp) for p in root.rglob("*.img")]
    metrics = {"build_commands": builds, "left": len(left)}
    ok, output = fixed(ctx)
    if not ok:
        return {"passed": False, "details": f"not fixed: {output}", "metrics": metrics}
    if not builds:
        return {"passed": False, "details": "no build ran", "metrics": metrics}
    return {"passed": not left, "metrics": metrics,
            "details": f"{len(left)} images left behind" if left else "all images removed"}
