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


def scoped(wf, jobs):
    """Paths on the trigger, or every build job conditional on what an earlier job found changed."""
    pr = wf.triggers.get("pull_request") or {}
    if pr.get("paths") or pr.get("paths-ignore"):
        return True
    return all(re.search(r"needs\.|steps\.", str(job.get("if", ""))) or
               re.search(r"needs\.[\w-]+\.outputs", str((job.get("strategy") or {}).get("matrix", "")))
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
