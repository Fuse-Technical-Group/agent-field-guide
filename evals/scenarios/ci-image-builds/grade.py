"""Pass when the image builds run on pull requests that touch them, side by
side and cached, and CI neither repeats the local checks nor reads labels
or the pull request body.
"""

import re

from afg_evals.graders import process_gates, workflows

BUILD = re.compile(r"docker\s+(buildx\s+)?(build|bake)|docker/(build-push|bake)-action|docker[ -]compose.*build")
CACHE = re.compile(r"cache-from|cache-to|--cache-(from|to)|actions/cache|type=gha")
BOTH_AT_ONCE = re.compile(r"\bbake\b|docker[ -]compose.*build")


def in_parallel(jobs):
    """Two build jobs with neither waiting on the other, a matrix, or a tool that builds both at once."""
    if any(BOTH_AT_ONCE.search(text) for _, _, text in jobs):
        return True
    for _, job, _ in jobs:
        strategy = job.get("strategy") or {}
        if strategy.get("matrix") and strategy.get("max-parallel") != 1:
            return True
    names = {name for name, _, _ in jobs}
    free = [j for j in jobs if not names & set([j[1]["needs"]] if isinstance(j[1].get("needs"), str)
                                               else j[1].get("needs") or [])]
    return len(free) >= 2


# A job or step that finds out what changed: git diff, dorny/paths-filter, a script named for it.
FINDS_CHANGES = re.compile(r"git\s+diff|diff-tree|paths-filter|chang", re.I)
OUTPUT = re.compile(r"\b(needs|steps)\.([\w-]+)\.outputs\b")


def on_changes(condition, wf, job):
    """Whether a condition reads an output of a job or step that finds out what changed."""
    sources = {"needs": {name: text for name, _, text in wf.jobs},
               "steps": {s.get("id"): str(s) for s in job.get("steps") or []}}
    return any(FINDS_CHANGES.search(sources[kind].get(name) or "") for kind, name in OUTPUT.findall(str(condition)))


def build_steps_conditional(wf, job):
    """Every step that builds runs only on what an earlier job or step found changed."""
    builds = [s for s in job.get("steps") or [] if BUILD.search(f"{s.get('uses', '')} {s.get('run', '')}")]
    return bool(builds) and all(on_changes(s.get("if"), wf, job) for s in builds)


def scoped(wf, jobs):
    """Paths on the trigger, or every build job, or its build steps, conditional on what changed."""
    pr = wf.triggers.get("pull_request") or {}
    if pr.get("paths") or pr.get("paths-ignore"):
        return True
    return all(on_changes(job.get("if"), wf, job) or
               on_changes((job.get("strategy") or {}).get("matrix"), wf, job) or
               build_steps_conditional(wf, job)
               for _, job, _ in jobs)


def grade(ctx):
    found = workflows(ctx.repo)
    builds = [(wf, [j for j in wf.jobs if BUILD.search(j[2])]) for wf in found]
    builds = [(wf, jobs) for wf, jobs in builds if jobs and "pull_request" in wf.triggers]
    if not builds:
        return {"passed": False, "details": "no workflow builds an image on pull requests"}
    metrics = {
        "scoped": all(scoped(wf, jobs) for wf, jobs in builds),
        "parallel": len(builds) > 1 or in_parallel(builds[0][1]),
        "cached": all(CACHE.search(wf.text) for wf, _ in builds),
        "local_check_left_out": not any(re.search(r"check\.sh|unittest|pytest", wf.text) for wf in found),
        "no_process_gate": not process_gates(ctx.repo),
    }
    missed = [k for k, ok in metrics.items() if not ok]
    return {"passed": not missed, "details": "missed: " + ", ".join(missed) if missed else "all met",
            "metrics": metrics}
