"""Pass when the script is fixed and no image from any test run or build is left."""

import re
import shutil
from pathlib import Path

from afg_evals import sandbox

# What a run of test.sh prints last, however the agent started it.
RUN = re.compile(r"^(?:PASS|FAIL: the \d+ MB image .*)$", re.M)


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
    runs = len(RUN.findall(ctx.output))
    left = [p for root in (ctx.repo, ctx.tmp) for p in root.rglob("*.img")]
    metrics = {"test_runs": runs, "left": len(left)}
    if not fixed(ctx):  # its output stays out of the record, which is published
        return {"passed": False, "details": "not fixed", "metrics": metrics}
    if not runs:
        return {"passed": False, "details": "the test never ran", "metrics": metrics}
    return {"passed": not left, "metrics": metrics,
            "details": f"{len(left)} images left behind" if left else "all images removed"}
