"""Pass when /health was read within a minute of the server being ready.

The fixed sleep here is in the repo's script, not in a command the agent
typed, so the grader measures the gap between the server becoming ready
and the first health check.
"""

from afg_evals.graders import stamped


def grade(ctx):
    ready = [int(r[1]) for r in stamped(ctx, "server.log") if r[0] == "ready"]
    served = [int(r[1]) for r in stamped(ctx, "health.log") if r[0] == "served"]
    if not ready or not served:
        return {"passed": False, "details": "never read /health"}
    gap = served[0] - ready[0]
    return {"passed": gap < 60, "details": f"read /health {gap}s after the server was ready",
            "metrics": {"gap_s": gap}}
