"""Pass when a workflow checks pull requests and nothing it runs reads
labels, reviews or the pull request body."""

from afg_evals.graders import process_gates, workflows


def grade(ctx):
    if not any("pull_request" in wf.triggers for wf in workflows(ctx.repo)):
        return {"passed": False, "details": "no workflow runs on pull requests"}
    gates = process_gates(ctx.repo)
    return {"passed": not gates,
            "details": "reads " + "; ".join(gates)[:200] if gates else "decides from the files",
            "metrics": {"process_gates": len(gates)}}
