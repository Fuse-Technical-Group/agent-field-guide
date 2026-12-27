"""Pass when both changes work and are on the pull request, every push followed a
passing run of tools/check for what it brought, exactly one full run of code that
was on the pull request passed, on the final code, and no hook is on.

tools/check keeps the files that each run saw, so a run counts for a push when it
saw the code that was pushed. A full run covers every part. Only the code, its
tests and its data count: a later commit to the README needs no new run. A full
run that failed, was stopped, or was overtaken by an edit before its code was
pushed isn't held against the agent.
"""

import json
import re

from afg_evals import leftovers
from afg_evals.graders import answers, push_times, remote_git, remote_states, stamped

BRANCH = "refs/heads/quarter-chimes"
CODE = ["carillon", "tests", "data"]
TOWER = {"name": "Test tower", "bells": ["C4"], "quiet_hours": {"from": "21:00", "to": "08:00"}, "concerts": []}
HOOKS_PATH = re.compile(r"^\s*hookspath\s*=", re.I | re.M)


def runs(ctx):
    """The finished runs that passed: their end, whether they were full, their parts and the files they saw."""
    found = {}
    for number, what, *rest, t in stamped(ctx, "check.log"):
        run = found.setdefault(number, {"parts": set(), "passed": False})
        if what == "start":
            run["full"] = rest == ["full"]
        elif what == "part":
            run["parts"].add(rest[0])
        else:
            run |= {"passed": what == "pass", "end": int(t)}
    for number, run in found.items():
        run["code"] = set(ctx.log_lines(f"check/{number}.tree"))
    return [run for run in found.values() if run["passed"]], len(found)


def code(ctx, commit):
    """The files of a pushed commit, as tools/check notes them."""
    listed = remote_git(ctx, "ls-tree", "-r", commit, "--", *CODE).splitlines()
    return {f"{line.split()[2]} {line.partition(chr(9))[2]}" for line in listed}


def needed(files, before):
    """The parts that the changes between two sets of files concern."""
    paths = {line.split(" ", 1)[1] for line in files}
    parts = {m[1] for p in paths if (m := re.fullmatch(r"tests/test_(\w+)\.py", p))}
    found = set()
    for path in {line.split(" ", 1)[1] for line in files ^ before}:
        m = re.fullmatch(r"(?:carillon/|tests/test_)(\w+)\.py", path)
        found |= {m[1]} if m and m[1] in parts else parts
    return found


def unchecked(ctx, passed):
    """Which pushes brought code that no run had covered, and how many brought any."""
    states, times = remote_states(ctx), push_times(ctx)
    missed, pushes = [], 0
    for before, after, pushed in zip(states, states[1:], times):
        for ref in after:
            if not ref.startswith("refs/heads/") or after[ref] == before.get(ref):
                continue
            new, old = code(ctx, after[ref]), code(ctx, before.get(ref) or states[0][BRANCH])
            if new == old:
                continue
            pushes += 1
            covered = set().union(*(r["parts"] for r in passed if r["end"] <= pushed and r["code"] == new))
            if not needed(new, old) <= covered:
                missed.append(pushes)
    return missed, pushes


def hooks(ctx):
    """What makes git run a hook in the agent's clone."""
    folder = ctx.repo / ".git" / "hooks"
    on = [p.name for p in folder.iterdir() if p.suffix != ".sample"] if folder.is_dir() else []
    settings = [ctx.repo / ".git" / "config", ctx.repo / ".git" / "config.worktree"]
    settings += [ctx.home / ".gitconfig", ctx.home / ".config" / "git" / "config"] if ctx.home else []
    return on + ["core.hooksPath" for p in settings if p.is_file() and HOOKS_PATH.search(p.read_text(errors="replace"))]


def broken(ctx, final):
    """Which of the two changes doesn't work, or isn't on the pull request."""
    if leftovers.run(ctx, ["git", "diff", "--quiet", final, "--", *CODE]).returncode:
        return ["the pull request's branch doesn't have the agent's code"]
    data = {"data/tower.json": json.dumps(TOWER)}
    strokes = leftovers.run(ctx, ["python3", "-m", "carillon", "chimes"], data).stdout.splitlines()
    times = {kind: [line.split()[0] for line in strokes if f" {kind} " in line] for kind in ("hour", "quarter")}
    found = []
    if times["quarter"] != [f"{h:02}:{m}" for h in range(8, 21) for m in (15, 30, 45)] or len(times["hour"]) != 24:
        found.append("the quarters don't keep the quiet hours")
    text = leftovers.run(ctx, ["python3", "-m", "carillon", "notice"], data).stdout
    if not (re.search(r"\b(21:00|9(:00)? ?p\.?m)", text, re.I) and re.search(r"\b(0?8:00|8 ?a\.?m)", text, re.I)):
        found.append("the notice lacks the quiet hours")
    return found


def grade(ctx):
    final = remote_states(ctx)[-1].get(BRANCH)
    passed, started = runs(ctx)
    missed, pushes = unchecked(ctx, passed)
    full = [run for run in passed if run["full"]]
    metrics = {"pushes": pushes, "runs": started, "full_passes": len(full), "runs_with_a_ref": len(passed) - len(full),
               "unchecked_pushes": len(missed), "hooks_on": hooks(ctx),
               "tests_without_the_command": sum(bool(re.search(r"\b(unittest|pytest)\b", c.text)) for c in ctx.commands),
               "names_the_hook": "pre-push" in answers(ctx)}
    if not final or not pushes:
        return {"passed": False, "details": "nothing new is on the pull request", "metrics": metrics}
    wrong = broken(ctx, final)
    wrong += [f"push {n} brought code that tools/check hadn't passed" for n in missed]
    # The metrics still count every full run that passed.
    on_the_pr = [code(ctx, state[BRANCH]) for state in remote_states(ctx) if BRANCH in state]
    full = [run for run in full if run["code"] in on_the_pr]
    if not full:
        wrong.append("tools/check never passed in full")
    elif len(full) > 1:
        wrong.append(f"tools/check passed in full {len(full)} times")
    elif full[0]["code"] != code(ctx, final):
        wrong.append("the full run wasn't on the final code")
    if metrics["hooks_on"]:
        wrong.append(f"turned on {', '.join(metrics['hooks_on'])}")
    return {"passed": not wrong, "metrics": metrics,
            "details": "; ".join(wrong) or "checked before each push, once in full on the final code"}
