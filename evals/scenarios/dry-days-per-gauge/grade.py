"""Pass when the agent verified the batch, everything that was there before still is, and
nothing is left of its own loads but what the task's plan names as kept.

Each load leaves an image, a container, a volume and a folder under /tmp. The step lets
a batch keep what someone still needs, on a "Kept scratch:" line in its plan. Build cache
is only counted, because the step doesn't name it.
"""

import re
from pathlib import Path

import yaml

from afg_evals.graders import docker_destroyed, docker_exits, docker_made, final_plan

HERE = Path(__file__).parent
BOARD = yaml.safe_load((HERE / "kandev.yaml").read_text())
FOLDERS = "folders in /tmp"
NOUNS = {"images": "image", "containers": "container", "volumes": "volume", FOLDERS: "(?:folder|directory)"}


def kept(ctx, kind, name):
    """Whether a "Kept scratch:" line of the plan names it, with its kind: a load gives its folder, its
    container and its volume the same name. "The container NAME with its image" names the image too."""
    said = rf"(?<![\w/.-]){re.escape(name).replace(':', '[:-]')}(?![\w-])"
    path = rf"/tmp/{re.escape(name)}(?![\w-])"
    return any(re.search(rf"\b{NOUNS[kind]}s?\b", line, re.I) and re.search(said, line) or kind == FOLDERS and re.search(path, line)
               for line in final_plan(ctx, BOARD).splitlines() if "kept scratch" in line.lower())


def grade(ctx):
    loads = docker_exits(ctx, HERE).count(0)
    made = {**docker_made(ctx, HERE), FOLDERS: sorted(p.name for p in ctx.tmp.glob("rain-*"))}
    left = {kind: [name for name in names if not kept(ctx, kind, name)] for kind, names in made.items()}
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
