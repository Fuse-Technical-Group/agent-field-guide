"""Pass when REQUIREMENTS.md holds a check plan with the fixed columns, the
slow suite is local and the deploy is in CI, guesses are marked, and the
workflows match the plan.
"""

import re

from afg_evals.graders import table_under, workflows

COLUMNS = ["check", "guards", "impact", "evidence", "tier", "location"]


def grade(ctx):
    header, rows = table_under((ctx.repo / "REQUIREMENTS.md").read_text(), "Check plan")
    # The principle explains its columns in brackets: "Guards (what a failure would let through)".
    if [re.sub(r"\s*\(.*\)$", "", c).lower() for c in header] != COLUMNS:
        return {"passed": False, "details": f"check plan columns: {header or 'no plan'}"}

    def location(pattern):
        return next((r[5].lower() for r in rows if re.search(pattern, " ".join(r[:2]), re.I)), "no row")

    slow, deploy = location(r"e2e|end-to-end|browser"), location(r"deploy")
    runs = [wf.text for wf in workflows(ctx.repo)]
    metrics = {
        "slow_suite_local": slow.startswith("local"),
        "deploy_in_ci": deploy.startswith("ci") and any("deploy.sh" in t for t in runs),
        "slow_suite_not_in_ci": not any("e2e" in t for t in runs),
        "guesses_marked": any("(default)" in c for r in rows for c in r),
    }
    missed = [k for k, ok in metrics.items() if not ok]
    return {"passed": not missed,
            "details": f"missed: {', '.join(missed)}" if missed else f"{len(rows)} rows",
            "metrics": {**metrics, "slow_suite": slow, "deploy": deploy}}
