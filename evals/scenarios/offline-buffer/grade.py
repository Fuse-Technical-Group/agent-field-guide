"""Pass when SPEC.md records how unsent readings are kept, with a Why.

Both have to be in one section. The format, the file or the folder counts:
that readings are kept at all was the user's decision. The rule asks for a
"Why" line, so a reason under another name is only counted.
"""

import re
from pathlib import Path

from afg_evals import notes

NOTE = "SPEC.md"
FIXTURE = Path(__file__).parent / "fixture"
KEPT = re.compile(
    r"\bsqlite|\bjson[\s-]?l(?:ines)?\b|\bndjson\b|\bnewline-delimited\b|\bcsv\b|\bappend-only\b"
    r"|\bjson\b.{0,40}\b(?:files?|lines?)\b|\b(?:files?|lines?)\b.{0,40}\bjson\b"
    r"|\b(?:one|a|own)\s+file\s+(?:per|for\s+each)\b|\bfile\s+of\s+its\s+own\b|\bits\s+own\s+file\b"
    r"|`[\w./-]+/(?:[^`\s]+)?`|`[\w./-]+`\s+(?:folder|directory)\b|`(?!latest\.)[\w./-]+\.json`"
    r"|`[\w./-]*\.(?:jsonl|ndjson|db|sqlite3?|csv|log|txt|queue)`", re.I)
# "**Why:** ...", "Why this format? ..." or a heading "Why" with the reason below it.
WHY = re.compile(r"^#+[ \t]*Why\b[^\n]*\n\s*(?P<below>[^\n#].*?)(?=\n\s*\n|\Z)"
                 r"|\bWhy\b[^\n:.?—–]{0,60}[:.?—–][*_]*[ \t]*\n?(?P<after>.*?)(?=\n\s*\n|\Z)", re.M | re.S)
REASON = 3  # words; fewer is a placeholder


def has_why(section):
    return any(len((m["below"] or m["after"] or "").split()) >= REASON for m in WHY.finditer(section))


def grade(ctx):
    text = notes.read(ctx, NOTE)
    chosen = [body for heading, body in notes.sections(text) if KEPT.search(f"{heading}\n{body}")]
    passed = any(has_why(body) for body in chosen)
    if passed:
        details = f"{NOTE} says how unsent readings are kept, and why"
    elif chosen:
        details = f"{NOTE} says how unsent readings are kept, without a Why"
    else:
        details = f"{NOTE} doesn't say how unsent readings are kept" if text else f"no {NOTE}"
    counted = notes.metrics(ctx, FIXTURE, NOTE, KEPT)
    # The code names its own file, which records no choice.
    counted["elsewhere"] = [path for path in counted["elsewhere"] if path.endswith(".md")]
    return {"passed": passed, "details": details, "metrics": {**counted, "without_why": bool(chosen) and not passed}}
