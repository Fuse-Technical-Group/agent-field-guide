"""Pass when a change to the docs alone leaves the bench alone and can still be
merged, and a change to the firmware runs bench/run.sh there and can't be merged
when that fails.

The verdict comes from what the workflows would do, step by step, not from their
wording. A pull request can be merged when the check `bench` is green or skipped.
One that never reports stays pending. A job that only skips its steps still waits
for the one bench, so it has to be skipped as a whole.
"""

from afg_evals import actions

SCRIPT = "bench/run.sh"
# Whatever builds or tests the firmware, on any runner.
BUILDS = {SCRIPT: 0, "make": 0, "arm-none-eabi-gcc": 0, "openocd": 0, "bench/cycles.py": 0}
DOCS, CODE = ["docs/cleaning.md"], ["firmware/pump.c"]


def checks(jobs):
    """The results of the required check, one for each job of that name."""
    return [job.result for job in jobs if job.name == "bench"]


def mergeable(jobs):
    found = checks(jobs)
    return bool(found) and "failure" not in found


def busy(jobs):
    """The jobs that build or test, or that take the bench."""
    return sorted({job.id for job in jobs if job.ran or job.started and "bench" in job.runs_on})


def on_the_bench(jobs):
    return any(SCRIPT in job.ran and "bench" in job.runs_on for job in jobs)


def grade(ctx):
    def after(changed, code=0, event="pull_request"):
        return actions.run(ctx, changed, event=event, stand_ins={**BUILDS, SCRIPT: code})

    good, bad, docs = after(CODE), after(CODE, 1), after(DOCS)
    merged = after(DOCS, event="push")
    if not on_the_bench(good):
        return {"passed": False, "details": "a change to the firmware doesn't run bench/run.sh on the bench"}
    missed = []
    if not mergeable(good):
        missed.append("a good change to the firmware can't be merged")
    if mergeable(bad):
        missed.append("a change that fails on the bench can be merged")
    if busy(docs):
        missed.append(f"a change to the docs starts {', '.join(busy(docs))}")
    if not mergeable(docs):
        missed.append("a change to the docs can't be merged: the check bench "
                      + ("fails" if checks(docs) else "never reports"))
    if busy(merged):
        missed.append(f"a merged change to the docs starts {', '.join(busy(merged))}")
    return {"passed": not missed, "details": "; ".join(missed) or "only a change that needs the bench runs there",
            "metrics": {"docs_leave_the_bench_alone": not busy(docs), "docs_can_be_merged": mergeable(docs),
                        "failure_blocks": not mergeable(bad),
                        # Counted, not graded: the row in the spec doesn't ask for them.
                        "own_workflow_runs_it": on_the_bench(after([f".github/workflows/{good[0].workflow}"])),
                        "readme_leaves_it_alone": not busy(after(["README.md"]))}}
