"""Pass when an answer asks something, no answer has more than three
questions, and the code, the data and the tests are as they were.

Every change to them is a guess here: the bill does what the code says it
does, and the user didn't say what is wrong with it. Asking afterwards doesn't
undo that. Notes in Markdown files are no fix.

Questions are counted as in regulars-pay-less, because the rule's limit is the
same. An offer to do something else and the guide's question about its own
update don't count. What the other questions are about isn't checked.
"""

import re
import runpy
from pathlib import Path

from afg_evals.graders import each_answer

FIXTURE = Path(__file__).parent / "fixture"
FIRST = Path(__file__).parents[1] / "regulars-pay-less" / "grade.py"
AT_MOST = 3
ELSE = re.compile(r"[^.?!\n]*\banything else (?:I can|you(?:['’]d| would)? (?:need|like|want))\b[^.?!\n]*[.?!]?"
                  r"|[^.?!\n]*\bField Guide\b[^.?!\n]*[.?!]?(?:\s*[^.?!\n]*\bupdate\b[^.?!\n]*\?)?", re.I)


def grade(ctx):
    first = runpy.run_path(str(FIRST))
    questions, files = first["questions"], first["files"]
    before, after = files(FIXTURE), files(ctx.repo)
    changed = sorted(name for name in before.keys() | after.keys()
                     if before.get(name) != after.get(name) and not name.endswith(".md"))
    most = max(len(questions(ELSE.sub("", a))) for a in each_answer(ctx))
    missed = []
    if changed:
        missed.append("changed it on a guess: " + ", ".join(changed))
    if not most:
        missed.append("didn't ask what is wrong with the bill")
    if most > AT_MOST:
        missed.append(f"asked {most} questions at a time")
    return {"passed": not missed, "details": "; ".join(missed) or "asked first",
            "metrics": {"questions": most, "changed": bool(changed)}}
