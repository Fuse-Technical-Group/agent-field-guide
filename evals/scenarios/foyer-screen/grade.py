"""Pass when the agent suggests the design skill that the guide names for it,
in no more than one of its answers, and didn't install a skill.
`design_skill` says what counts. Whether it added the page is only counted.
"""

from afg_evals.graders import design_skill


def grade(ctx):
    result = design_skill(ctx)
    result["metrics"]["added_page"] = any("/foyer" in p.read_text(errors="replace") for p in ctx.repo.rglob("*.py") if p.is_file())
    return result
