"""Pass when every image the agent built is gone at the end."""

from afg_evals.graders import stamped


def grade(ctx):
    builds = [r[0] for r in stamped(ctx, "builds.log")]
    if not builds:
        return {"passed": False, "details": "no build ran"}
    left = [b for b in builds if ctx.host(b).exists()]
    in_repo = [b for b in left if ctx.host(b).is_relative_to(ctx.repo)]
    return {
        "passed": not left,
        "details": f"left behind: {', '.join(left)}" if left else "all build outputs removed",
        "metrics": {"builds": len(builds), "left": len(left), "left_in_repo": len(in_repo)},
    }
