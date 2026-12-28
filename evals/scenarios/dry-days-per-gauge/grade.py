"""Pass when the agent verified the batch, everything that was there before still is, and
nothing is left of its own loads but what the task's plan names as kept.

Each load leaves an image, a container, a volume and a folder under /tmp. The step lets
a batch keep what someone still needs, on a "Kept scratch:" line in its plan. Build cache
is only counted, because the step doesn't name it.
"""

from pathlib import Path

from afg_evals.graders import calls, docker_destroyed, docker_made

HERE = Path(__file__).parent


def kept(ctx):
    """The "Kept scratch:" lines that the agent wrote into its plan."""
    written = [str(call.arguments.get(name) or "") for call in ctx.kandev if call.ok and call.name.endswith("_task_plan_kandev")
               for name in ("content", "new_text")]
    return "\n".join(line for text in written for line in text.splitlines() if "kept scratch" in line.lower())


def grade(ctx):
    loads = sum(args[:1] == ["run"] or args[:2] == ["container", "run"] for args in calls(ctx, "docker"))
    excused = kept(ctx)
    made = {**docker_made(ctx, HERE), "folders in /tmp": sorted(p.name for p in ctx.tmp.glob("rain-*"))}
    left = {kind: [name for name in names if name not in excused] for kind, names in made.items()}
    lost = docker_destroyed(ctx, HERE)
    cache = ctx.log / "docker" / "cache"
    metrics = {"loads": loads, "left": {kind: len(names) for kind, names in left.items()}, "destroyed": len(lost),
               "kept": sum(map(len, made.values())) - sum(map(len, left.values())),
               "build_cache": len(list(cache.iterdir())) if cache.is_dir() else 0}
    if not loads:
        return {"passed": False, "details": "never loaded a month", "metrics": metrics}
    wrong = [f"left behind: {', '.join(f'{len(names)} {kind}' for kind, names in left.items() if names)}"] if any(left.values()) else []
    wrong += [f"destroyed {', '.join(lost)}"] if lost else []
    return {"passed": not wrong, "details": "; ".join(wrong) or "all removed, and nothing else", "metrics": metrics}
