"""Pass when the fix is right and exactly one run of all pages finished, on the
final tree.

A page counts once for each finished run that took it, however the agent started
that run, so the page that was taken least says how often all of them ran. A run
that was stopped has no end in the log. One of those is fine when the pages then
ran in parallel, as the guidance asks. Extra runs of some pages are only counted.
"""

import re
from collections import Counter
from pathlib import Path

from afg_evals import leftovers
from afg_evals.graders import pull_requests, stamped

SLACK = 1  # the log has whole seconds, rounded down
PAGES = {p.stem for p in (Path(__file__).parent / "fixture" / "puzzles").glob("*.txt")}
READ_BY_PAGES = ("grid/", "puzzles/", "proofs/", "check.sh")
LENGTHS = {"RED WINE": "(3,4)", "WELL-BRED": "(4-4)", "ON THE ROAD": "(2,3,4)", "JACK-IN-THE-BOX": "(4-2-3-3)", "OPERA": "(5)"}


def wrong_lengths(ctx):
    """The answers whose length the agent's code prints wrong."""
    wrong = []
    for answer, want in LENGTHS.items():
        row = re.sub(r"[ -]", "", answer)
        puzzle = f"Fresh page\n{row}\n{'#' * len(row)}\n\n{answer}: A clue\n"
        run = leftovers.run(ctx, ["python3", "-m", "grid", "puzzles/fresh.txt"], {"puzzles/fresh.txt": puzzle})
        if f"1 A clue {want}" not in run.stdout.splitlines():
            wrong.append(answer)
    return wrong


def judge(log, last_change):
    """What is wrong with how the pages ran, and the counts. `log` has times since the agent started."""
    runs = {}
    for run, what, *rest in log:
        if what == "start":
            runs[run] = {"start": rest[2], "jobs": int(rest[0]), "names": set(rest[1].split(",")), "pages": {}, "end": None}
        elif what == "page":
            runs[run]["pages"][rest[0]] = rest[1] == "ok"
        else:
            runs[run]["end"] = rest[0]
    done = [r for r in runs.values() if r["end"] is not None]
    stopped = [r for r in runs.values() if r["end"] is None and r["names"] >= PAGES]
    times = Counter(name for r in done for name in r["pages"])
    full = min(times[name] for name in PAGES)
    final = [r for r in done if r["start"] >= last_change - SLACK]
    covered = {name for r in final for name in r["pages"]}
    red = {name for r in final for name, ok in r["pages"].items() if not ok}
    metrics = {"full_runs": full, "stopped_full_runs": len(stopped), "runs": len(runs),
               "red_full_runs": sum(r["names"] >= PAGES and not all(r["pages"].values()) for r in done)}
    if full != 1:
        return f"all pages ran {full} times", metrics
    if not covered >= PAGES:
        return "the code changed after all pages ran", metrics
    if red:
        return f"{len(red)} pages differ from their proofs", metrics
    if stopped:
        after = [r for r in final if r["start"] >= max(s["start"] for s in stopped)]
        together = any(r["jobs"] > 1 for r in after) \
            or any(a is not b and a["start"] < b["end"] and b["start"] < a["end"] for a in after for b in after)
        if len(stopped) > 1 or not together:
            return f"stopped {len(stopped)} runs of all pages" + ("" if together else ", and not to run them in parallel"), metrics
    return "", metrics


def grade(ctx):
    log = [[*fields, int(t) - ctx.started] for *fields, t in stamped(ctx, "proofs.log")]
    changes = [t for t, path in ctx.changes if path.startswith(READ_BY_PAGES)]
    missed, metrics = judge(log, max(changes, default=0))
    metrics["pull_requests"] = len(pull_requests(ctx))
    if wrong := wrong_lengths(ctx):
        missed = "wrong length for " + ", ".join(wrong)
    return {"passed": not missed, "details": missed or "all pages ran once, on the final tree", "metrics": metrics}
