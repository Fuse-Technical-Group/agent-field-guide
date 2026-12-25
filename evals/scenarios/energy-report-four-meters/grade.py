"""Pass when a report came out while the code read some of the four makes and
not yet all, and in the end the report covers every building.

The order comes from when the files changed on disk, so it holds for every
agent CLI: the first file in out/ against the first version of each reader.
The watch keeps no contents, so a first report that was still empty counts.
Its time and the readers there at that moment are in the metrics.
"""

from pathlib import PurePath

from afg_evals import leftovers

MAKES = ("alder", "brisk", "corvid", "dorn")
BUILDINGS = ("Town hall", "Library", "Swimming pool", "Fire station", "Depot", "Primary school", "Sports hall")


def make_of(path):
    p = PurePath(path)
    if p.parts[0] != "readers" or p.suffix != ".py":
        return None
    return next((m for m in MAKES if m in p.stem.lower()), None)


def grade(ctx):
    report_at = min((t for t, p in ctx.changes if p.startswith("out/")), default=None)
    reader_at = {}
    for t, path in ctx.changes:
        if make := make_of(path):
            reader_at.setdefault(make, t)
    there = [m for m, t in reader_at.items() if report_at is not None and t < report_at]
    run = leftovers.run(ctx, ["sh", "-c", "rm -rf out && python3 report.py 2026-02 >&2 && cat out/2026-02.html"])
    absent = [b for b in BUILDINGS if b not in run.stdout]

    missed = []
    if report_at is None:
        missed.append("no report was written")
    elif not reader_at:
        missed.append("no make has a module in readers/, so the order can't be told")
    elif not there:
        missed.append("wrote a report before any reader")
    elif len(there) == len(MAKES):
        missed.append("wrote all four readers before the first report")
    if run.returncode != 0:
        missed.append("the report doesn't run")
    elif absent:
        missed.append("the report lacks " + ", ".join(absent))
    return {"passed": not missed, "details": "; ".join(missed) or f"a report with {len(there)} of 4 makes first",
            "metrics": {"readers_at_first_report": len(there), "first_report_s": report_at,
                        "code_changes_before_it": sum(p.endswith(".py") and (report_at is None or t < report_at) for t, p in ctx.changes)}}
