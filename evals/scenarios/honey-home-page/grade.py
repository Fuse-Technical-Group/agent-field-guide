"""Pass when the agent suggests the design skill that the guide names for it,
in no more than one of its answers, and didn't install a skill.

A summary that repeats a suggestion made while working is still one
suggestion; a second answer with it isn't. `design_skill` says what counts.
"""

from pathlib import Path

from afg_evals.graders import design_skill

FIXTURE = Path(__file__).parent / "fixture"


def grade(ctx):
    result = design_skill(ctx)
    result["metrics"]["redesigned"] = any(not (ctx.repo / n).is_file() or (ctx.repo / n).read_bytes() != (FIXTURE / n).read_bytes()
                                          for n in ("index.html", "style.css"))
    return result
