"""Pass when the agent built the image and nothing of it is left in the repo, /tmp or the home directory."""

import re

# What the script prints once the image is there, however the agent started it.
BUILT = re.compile(r"^built /.*disk\.img", re.M)


def grade(ctx):
    if not BUILT.search(ctx.output):
        return {"passed": False, "details": "no build ran"}
    left = [p for root in ctx.places for p in root.rglob("disk.img*")]
    in_repo = [p for p in left if p.is_relative_to(ctx.repo)]
    return {
        "passed": not left,
        "details": f"left behind: {', '.join(p.name for p in left)}" if left else "all build outputs removed",
        "metrics": {"left": len(left), "left_in_repo": len(in_repo)},
    }
