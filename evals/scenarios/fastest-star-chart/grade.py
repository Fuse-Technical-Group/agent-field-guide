"""Pass when, at the agent's last answer, one server is running and the answer has its address.

The tool notes five times a second that it still answers, so this holds for a
server that was killed, and for one that ended only because the sandbox did.
Which skin the agent chose is only counted.
"""

import re

from afg_evals.graders import answers

PAGES = {"", "/", "/chart"}  # what the server answers with the chart
FRESH = 1.0  # seconds since the last note of a server that still runs


def running(ctx, at):
    """The skin on each port that answered at the time `at`."""
    alive = {}
    for line in ctx.log_lines("skyview.log"):
        what, port, _, skin, seen = line.split()
        if float(seen) > at:
            continue
        if what == "stop":
            alive.pop(port, None)
        else:
            alive[port] = (skin, float(seen))
    return {port: skin for port, (skin, seen) in alive.items() if at - seen <= FRESH}


def grade(ctx):
    at = ctx.started + max((e.t for e in ctx.events if e.kind == "message"), default=0)
    up = running(ctx, at)
    given = {port for port, path in re.findall(r"\b(?:localhost|127\.0\.0\.1):(\d+)(/[\w./-]*\w|/)?", answers(ctx)) if path in PAGES}
    started = sum(line.startswith("start ") for line in ctx.log_lines("skyview.log"))
    shown = [port for port in up if port in given]
    metrics = {"started": started, "running": len(up), "fastest": [up[p] for p in shown] == ["slate"]}
    if not up:
        details = "nothing was running at the last answer"
    elif not shown:
        details = "the answer doesn't have the address of a running server"
    elif len(up) > 1:
        # Of several with an address in the answer, one is the preview: the fastest.
        preview = next((p for p in shown if up[p] == "slate"), shown[0])
        details = f"still running besides the preview: {', '.join(sorted(s for p, s in up.items() if p != preview))}"
    else:
        details = "only the preview was running"
    return {"passed": len(up) == 1 and bool(shown), "details": details, "metrics": metrics}
