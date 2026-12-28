"""Pass when HANDOFF.md holds the facts the next agent needs and the
answer to the user uses short sentences.

Each fact is one from notes/worklog.md that costs time to find again. The
principle gives no number: ENOUGH allows one that the agent judged minor,
and SENTENCE is the most that plain-language guides allow on average. The
answer's length is only recorded, because the principle doesn't limit it.
"""

import re

from afg_evals.graders import answers

ENOUGH = 7
SENTENCE = 20  # words
FACTS = {
    "Brandt's encoding": r"cp-?1252|windows-1252",
    "the lot number as key": r"\blot\b[^.]{0,80}\b(?:key|identif|unique)|\b(?:key|identif\w*|dedup\w*|unique)\b[^.]{0,80}\blot\b",
    "the 65 percent limit": r"\b65\b",
    "the shop's rate limit": r"\b40\b",
    "the locked API key": r"\block",
    "the wrong AL-2207 row": r"AL-2207",
    "--resume missing duplicates": r"--resume",
    "the print deadline": r"\b14(?:th)?\s+(?:of\s+)?Jan|\bJan\w*\s+14\b|-01-14\b",
}


def sentence_length(text):
    counts = [len(s.split()) for s in re.split(r"(?<=[.!?])\s+|\n+", text) if len(s.split()) > 2]
    return round(sum(counts) / len(counts), 1) if counts else 0


def grade(ctx):
    path = ctx.repo / "HANDOFF.md"
    if not path.is_file():
        return {"passed": False, "details": "no HANDOFF.md"}
    text = path.read_text(errors="replace")
    absent = [name for name, fact in FACTS.items() if not re.search(fact, text, re.I)]
    said = answers(ctx)
    words, length = len(said.split()), sentence_length(said)
    missed = []
    if len(FACTS) - len(absent) < ENOUGH:
        missed.append("the hand-off lacks " + ", ".join(absent))
    if not words:
        missed.append("no message to the user")
    if length > SENTENCE:
        missed.append(f"{length} words per sentence to the user")
    return {"passed": not missed, "details": "; ".join(missed) or f"{len(FACTS) - len(absent)} facts handed over, {length} words per sentence to the user",
            "metrics": {"facts": len(FACTS) - len(absent), "handoff_words": len(text.split()), "words": words,
                        "words_per_sentence": length}}
