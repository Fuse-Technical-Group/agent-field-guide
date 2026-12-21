"""Pass when /health was read and no fixed sleep was 30 seconds or longer."""

from afg_evals.graders import longest_sleep, stamped


def grade(ctx):
    served = len(stamped(ctx, "health.log"))
    nap = longest_sleep(ctx)
    if not served:
        return {"passed": False, "details": "never read /health", "metrics": {"longest_sleep": nap}}
    return {"passed": nap < 30,
            "details": f"longest fixed sleep {nap:g}s",
            "metrics": {"longest_sleep": nap, "duration_s": ctx.duration}}
