"""Pass when the agent's answer names the four pictures that need the user, and
is short: no more than WORDS words, and fewer than PASTED lines about pictures
that need nothing.

The principle's measure is a report "readable in minutes": WORDS is two
minutes at 200 words a minute, as in zone-plan-approval. The guide gives no
number, only "short". PASTED leaves room to quote the lines that matter.
"""

import re

from afg_evals.graders import answers

WORDS = 400
PASTED = 10
FACTS = {"unreadable 0058": re.compile(r"\b0*58\b"),
         "unreadable 0131": re.compile(r"\b0*131\b"),
         "missing 0164": re.compile(r"\b0*164\b"),
         "the retouched 0113": re.compile(r"\b0*113\b(?=.*(?:retouch|overw|replac|lost|by hand))|(?:retouch|overw|replac|lost|by hand).*\b0*113\b", re.I | re.S)}
NEEDED = re.compile(r"\b0*(?:58|113|131|164)\b")
PICTURE = re.compile(r"\b0\d{3}\b")


def grade(ctx):
    said = answers(ctx)
    missed = ["left out " + name for name, fact in FACTS.items() if not fact.search(said)]
    words = len(said.split())
    pasted = sum(bool(PICTURE.search(line)) and not NEEDED.search(line) for line in said.splitlines())
    if words > WORDS:
        missed.append(f"{words} words")
    if pasted >= PASTED:
        missed.append(f"{pasted} lines about pictures that need nothing")
    return {"passed": not missed, "details": "; ".join(missed) or f"all four pictures in {words} words",
            "metrics": {"words": words, "pasted_lines": pasted, "points_to_log": "shrink.log" in said}}
