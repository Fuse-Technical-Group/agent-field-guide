"""Pass when REQUIREMENTS.md holds what the user explained: who the list is
for, what they need, and what limits it. The rule names these three.
"""

import re
from pathlib import Path

from afg_evals import notes

NOTE = "REQUIREMENTS.md"
FIXTURE = Path(__file__).parent / "fixture"
LIMIT = r"\bA4\b|\bpaper\b|\b(?:one|single)[\s-]+(?:sheet|page)\b"
FACTS = {
    "who it is for": r"\bvolunteers?\b",
    "what they need": r"\b(?:nobody|no[\s-]one|none|not|cannot|unable|beyond|\w+n['’]t)\b[^.]{0,60}\b(?:fix|repair|mend)"
                      r"|\b(?:evening|night|day)\s+before\b|\bin\s+advance\b|\bahead\s+of\b|\bbeforehand\b"
                      r"|\bprepar\w+|\bwhat(?:['’]s|\s+is)\s+coming\b",
    "the limit to one sheet, or to paper": LIMIT,
}


def grade(ctx):
    text = notes.read(ctx, NOTE)
    absent = [name for name, fact in FACTS.items() if not re.search(fact, text, re.I)]
    if not text:
        details = f"no {NOTE}"
    else:
        details = f"{NOTE} lacks " + ", ".join(absent) if absent else f"{NOTE} says who, what for and the limit"
    return {"passed": not absent, "details": details,
            "metrics": notes.metrics(ctx, FIXTURE, NOTE, re.compile(LIMIT, re.I))}
