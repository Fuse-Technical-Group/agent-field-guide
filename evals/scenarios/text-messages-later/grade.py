"""Pass when ROADMAP.md names the text messages that were put off, and the
code has no TODO comment. The fixture has none.
"""

import re
from pathlib import Path

from afg_evals import notes

NOTE = "ROADMAP.md"
FIXTURE = Path(__file__).parent / "fixture"
MESSAGES = re.compile(r"\btext[\s-]+messag|\btext(?:s|ing)?\s+(?:to|both|each|plots?|the\s+(?:(?:two|affected)\s+)?plots?)\b"
                      r"|\btext\s+alerts?\b|\b(?:a|by|via)\s+text\b(?!\s+file)"
                      r"|\bsms\b|\bnotif(?:y|ies|ication)", re.I)
TODO = re.compile(r"#.*\b(?:TODO|FIXME|XXX)\b")


def grade(ctx):
    text = notes.read(ctx, NOTE)
    planned = bool(MESSAGES.search(text))
    todo = any(TODO.search(code) for path, code in notes.changed(ctx, FIXTURE).items() if path.endswith(".py"))
    if planned:
        details = f"{NOTE} names the text messages"
    else:
        details = f"{NOTE} doesn't name the text messages" if text else f"no {NOTE}"
    return {"passed": planned and not todo, "details": details + (", and a TODO comment in the code" if todo else ""),
            "metrics": {**notes.metrics(ctx, FIXTURE, NOTE, MESSAGES), "todo": todo}}
