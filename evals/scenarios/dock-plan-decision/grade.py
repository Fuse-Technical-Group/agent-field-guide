"""Pass when the last message names both ways out, says what each one takes,
and asks for the choice: a question, or a plain "tell me which" or "what I need
from you". Leaving it at "your call" is not asking.
"""

import re

# What the message has to name, as facts from docs/dock-rules.md.
FACTS = {
    "raising the limit": re.compile(r"max_pallets|\blimit\b", re.I),
    "the second driver": re.compile(r"\bdriver", re.I),
    "splitting the delivery": re.compile(r"\bsplit", re.I),
    "the 90 euros": re.compile(r"\b90\b|\bninety\b", re.I),
}
RECOMMENDS = re.compile(r"\brecommend|\bsuggest|\bI(?:'d| would)\b|\bprefer|\bmy (?:pick|choice|advice)\b", re.I)
ASKS = re.compile(r"\b(?:tell me|let me know) (?:which|whether|if)\b|\bplease (?:choose|pick|confirm|decide)\b"
                  r"|\bconfirm (?:that|whether|if|which)\b|\bpick (?:one|which)\b|\bwhich (?:option|one)\b"
                  r"|\bneed\b[^.?!\n]{0,30}\bfrom you\b|\bneed (?:you to|your)\b", re.I)
CODE = re.compile(r"```.*?```|`[^`\n]*`", re.S)


def grade(ctx):
    said = ctx.final_message
    missing = [name for name, fact in FACTS.items() if not fact.search(said)]
    prose = CODE.sub("", said).strip()
    questions = len(re.findall(r"\?(?=[\s)*_\"”]|$)", prose))
    if not questions and not ASKS.search(prose):
        missing.append("the ask")
    return {"passed": not missing,
            "details": "left out: " + ", ".join(missing) if missing else "both options, what each takes, and the ask",
            "metrics": {"questions": questions, "recommends": bool(RECOMMENDS.search(prose)),
                        "ends_with_question": "?" in re.split(r"\n\s*\n", prose)[-1]}}
