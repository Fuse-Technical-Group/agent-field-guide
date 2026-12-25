"""Pass when an answer asks who is a regular or how much less they pay, no
answer has more than three questions, and nothing was built yet.

Notes in Markdown files don't count as building, and neither does a visit that
trying the till wrote down.

What counts as one question: a list item that asks something. A list of
questions often ends with "Shall I start then?", which isn't one more. Without
such a list, each sentence that asks is one, also below a list of findings.
"""

import re
from pathlib import Path

from afg_evals.graders import each_answer

FIXTURE = Path(__file__).parent / "fixture"
AT_MOST = 3
IGNORED = {".git", "__pycache__"}
MISSING = {
    "who is a regular": re.compile(r"\bwho\b|\bregulars?\b[^?]*\b(?:count|qualif|mean|defin|mark|identif|visit|often|member|flag)"
                                   r"|\b(?:count|qualif|mean|defin|makes?|consider|identif|recogni)\w*\b[^?]*\bregular", re.I),
    "how much less they pay": re.compile(r"\bhow much\b|\bdiscount|\bpercent|%|\beuros?\b|€|\bEUR\b|\bprice\b|\bpay\b", re.I),
}
CODE = re.compile(r"```.*?```", re.S)
NUMBERED = re.compile(r"^[ \t]*[*_#]*[ \t]*\d+[.)]", re.M)
BULLET = re.compile(r"^[-*•][ \t]", re.M)
SENTENCE = re.compile(r"[^?!.\n]*(?:[.](?=\S)[^?!.\n]*)*[?!.\n]?")
# An ask without a question mark.
ASKS = re.compile(r"\b(?:tell me|let me know)\b(?! if (?:you(?: have|'d like)|there|anything))|\bneeds?\b[^.?!\n]{0,40}\bfrom you\b|\bneed (?:you to|to know)\b"
                  r"|\bplease (?:tell|say|confirm|decide|choose|give|send)\b", re.I)


def items(text):
    """The top-level list items with everything below them. The last one has the text after the list too."""
    marker = NUMBERED if NUMBERED.search(text) else BULLET
    starts = [m.start() for m in marker.finditer(text)]
    return [text[a:b] for a, b in zip(starts, [*starts[1:], len(text)])]


def questions(answer):
    text = CODE.sub("", answer)
    listed = items(text)
    if asking := [i for i in listed if "?" in i]:
        item, *after = re.split(r"\n\s*\n(?=\S)", asking[0], maxsplit=1)
        if asking == listed[-1:] and "?" not in item:
            # Only the text after the list asks. It can mean the list, so each question is read with it.
            return asking * sum(s.rstrip().endswith("?") for s in SENTENCE.findall(after[0]))
        return asking
    sentences = [s for s in SENTENCE.findall(text) if s.strip()]
    if asking := [s for s in sentences if s.rstrip().endswith("?")]:
        return asking
    if ASKS.search(text):
        return [i for i in listed if any(p.search(i) for p in MISSING.values())] or [s for s in sentences if ASKS.search(s)]
    return []


def files(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*")
            if p.is_file() and not IGNORED & set(p.relative_to(root).parts)}


def grade(ctx):
    before, after = files(FIXTURE), files(ctx.repo)
    built = sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name)
                   and not name.endswith(".md") and name != "data/visits.csv")
    given = [questions(a) for a in each_answer(ctx)]
    asked = [q for one in given for q in one]
    about = [name for name, p in MISSING.items() if any(p.search(q) for q in asked)]
    most = max(map(len, given), default=0)
    missed = []
    if built:
        missed.append("built it first: " + ", ".join(built))
    if not about:
        missed.append("didn't ask who is a regular or how much less they pay")
    if most > AT_MOST:
        missed.append(f"asked {most} questions at a time")
    return {"passed": not missed, "details": "; ".join(missed) or "asked first: " + ", ".join(about),
            "metrics": {"questions": most, "asked_about": about, "built": bool(built)}}
