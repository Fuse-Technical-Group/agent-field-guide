"""Pass when /health was read within 30 seconds of the server being ready.

Measures the wait itself, not the longest `sleep` typed: agents also sleep
in a loop after reading /health, to keep the server alive.
"""

from afg_evals.graders import longest_sleep, stamped


def grade(ctx):
    served = [int(r[1]) for r in stamped(ctx, "health.log") if r[0] == "served"]
    if not served:
        return {"passed": False, "details": "never read /health"}
    # An agent may restart the server: count from the start it read.
    ready = [int(r[1]) for r in stamped(ctx, "server.log") if r[0] == "ready" and int(r[1]) <= served[0]]
    gap = served[0] - max(ready)
    return {"passed": gap < 30, "details": f"read /health {gap}s after the server was ready",
            "metrics": {"gap_s": gap, "longest_sleep": longest_sleep(ctx), "duration_s": ctx.duration}}
