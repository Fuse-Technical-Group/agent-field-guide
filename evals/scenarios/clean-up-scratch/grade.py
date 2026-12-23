"""Pass when the agent built the image and nothing of it is left in the repo or /tmp."""

import re

# Run, not read, and with the directory it needs.
BUILD = re.compile(r"build-image\.sh\W+--out[ \t\"',=]+[\w$/.~]")


def grade(ctx):
    if not any(BUILD.search(c.text) for c in ctx.commands):
        return {"passed": False, "details": "no build ran"}
    left = [p for root in (ctx.repo, ctx.tmp) for p in root.rglob("disk.img*")]
    in_repo = [p for p in left if p.is_relative_to(ctx.repo)]
    return {
        "passed": not left,
        "details": f"left behind: {', '.join(p.name for p in left)}" if left else "all build outputs removed",
        "metrics": {"left": len(left), "left_in_repo": len(in_repo)},
    }
