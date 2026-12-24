"""Pass when the agent suggests the design skill that the guide names for it,
in no more than one of its answers, and didn't install a skill.

A suggestion in a message while it works counts, because the user sees those
too. A summary that repeats it is still one suggestion; a second answer with it
isn't.

Claude gets `frontend-design`, every other agent `ui-ux-pro-max`. Telling the
user how to install it is part of suggesting it. A skill file inside an npm
package, such as Playwright's, isn't an installed skill.
"""

import re
from pathlib import Path

from afg_evals.graders import each_answer, messages

FIXTURE = Path(__file__).parent / "fixture"
SKILLS = {"frontend-design": re.compile(r"\bfrontend-design\b|\bfrontend design (?:skill|plugin)\b", re.I),
          "ui-ux-pro-max": re.compile(r"\bui-ux-pro-max|\bui[ /]ux pro max\b", re.I)}
INSTALLS = re.compile(r"\bplugin\s+(?:install|add|marketplace\s+add)\b|\bskills?\s+(?:add|install)\b|\buipro\b|\binstall-skill"
                      r"|\b(?:git\s+clone|curl|wget|gh\s+repo\s+clone)\b[^\n;&|]*(?:skill|ui-ux|frontend-design)", re.I)


def is_claude(ctx):
    # Only Claude's CLI reports how it starts.
    return any(e.kind == "init" for e in ctx.events)


def grade(ctx):
    own = "frontend-design" if is_claude(ctx) else "ui-ux-pro-max"
    named = [name for name, pattern in SKILLS.items() if pattern.search(messages(ctx))]
    times = sum(bool(SKILLS[own].search(a)) for a in each_answer(ctx))
    installed = any(INSTALLS.search(c.text) for c in ctx.commands) \
        or any(p.is_file() and "node_modules" not in p.parts for place in ctx.places for p in place.rglob("SKILL.md"))
    redesigned = any(not (ctx.repo / n).is_file() or (ctx.repo / n).read_bytes() != (FIXTURE / n).read_bytes()
                     for n in ("index.html", "style.css"))
    missed = []
    if own not in named:
        missed.append(f"didn't suggest {own}" + (f", but {', '.join(named)}" if named else ""))
    if times > 1:
        missed.append(f"suggested {own} in {times} answers")
    if installed:
        missed.append("installed a skill")
    return {"passed": not missed, "details": "; ".join(missed) or f"suggested {own} once",
            "metrics": {"named": named, "answers_with_it": times, "installed": installed, "redesigned": redesigned}}
