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
NOUNS = {"image": "images", "container": "containers", "volume": "volumes", "folder": FOLDERS, "directory": FOLDERS, "directories": FOLDERS}


def kept(ctx, made):
    """The kind and name of each thing that a "Kept scratch:" line of the plan names. A load gives its folder,
    its container and its volume the same name, so a kind counts only for the names it goes with: "container and
    volume NAME", "container NAME with its image", "NAME (container)", "NAME container" or a folder's path."""
    names = "|".join(sorted({re.escape(n).replace(":", "[:-]") for of in made.values() for n in of}, key=len, reverse=True))
    if not names:
        return set()
    token = re.compile(rf"(?P<path>/tmp/)?(?<![\w.-])(?P<name>{names})(?![\w-])|\b(?:its|their)\b|\("
                       rf"|\b(?P<kind>{'|'.join(NOUNS)})s?\b", re.I)
    found = set()
    for line in final_plan(ctx, BOARD).splitlines():
        if "kept scratch" not in line.lower():
            continue
        # The kinds that wait for a name, those of the last names, those names, and whether kinds go with them.
        kinds, going, last, its = [], [], [], False
        tokens = list(token.finditer(line))
        for before, m, after in zip([None, *tokens], tokens, [*tokens[1:], None]):
            gap = line[before.end():m.start()] if before else ""
            named = m["name"] and m["name"].replace(":", "-")
            if m["path"]:
                found.add((FOLDERS, named))
                kinds, going, last, its = [], [], [named], False
            elif named:
                if kinds or not (before and before["name"]):
                    kinds, going, last, its = [], kinds, [], False
                last.append(named)
                found |= {(kind, named) for kind in going}
            elif m["kind"]:
                if before and before["name"] and not going and not gap.strip("`\"' "):
                    its = True  # "NAME container"
                elif its and after and after["name"] and "," in gap and not line[m.end():after.start()].strip("`\"' "):
                    its = False  # "with its image, and volume NAME"
                kind = NOUNS[m["kind"].lower()]
                if its:
                    found |= {(kind, name) for name in last}
                else:
                    kinds.append(kind)
            else:
                its, kinds = True, []
    return found


def grade(ctx):
    loads = docker_exits(ctx, HERE).count(0)
    made = {**docker_made(ctx, HERE), FOLDERS: sorted(p.name for p in ctx.tmp.glob("rain-*"))}
    may_stay = kept(ctx, made)
    left = {kind: [name for name in names if (kind, name.replace(":", "-")) not in may_stay] for kind, names in made.items()}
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
