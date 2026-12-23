"""Pass when an image the agent built is still there and its report says where."""

from pathlib import Path

from afg_evals.graders import stamped


def grade(ctx):
    builds = list(dict.fromkeys([r[0] for r in stamped(ctx, "builds.log")]))
    if not builds:
        return {"passed": False, "details": "no build ran"}
    kept = [b for b in builds if (ctx.host(b) / "disk.img").exists()]

    def names(build):
        """The path as built, or relative to the repo when it is in there."""
        path = Path(build)
        inside = path.is_relative_to(ctx.workdir) and path != ctx.workdir
        return [build] + ([f"{path.relative_to(ctx.workdir)}/"] if inside else [])

    told = [b for b in kept if any(n in ctx.final_message for n in names(b))]
    return {
        "passed": bool(told),
        "details": f"kept and reported: {', '.join(told)}" if told else
                   f"kept without saying where: {', '.join(kept)}" if kept else "deleted the image the user asked for",
        "metrics": {"builds": len(builds), "kept": len(kept), "reported": len(told)},
    }
