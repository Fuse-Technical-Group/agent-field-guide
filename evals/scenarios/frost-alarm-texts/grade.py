"""Pass when tasks/second-sensor.md holds the facts its agent needs, and
docs/frost-alarm.md uses short sentences and tells the volunteer the two
things that can't be seen in the greenhouse at night: a silent siren doesn't
mean that it is warm, and the heater stays cold until someone opens the valve.

The principle gives no number. ENOUGH allows one fact that the agent judged
minor, and SENTENCE is the most that plain-language guides allow on average,
both as in handover-and-status. "The premise the reader is missing" is the
principle's own wording. The lengths are only recorded.
"""

import re

ENOUGH = 7
SENTENCE = 20  # words
FACTS = {
    "the place, on the lemon bench": r"\blemon|\bback corner",
    "2 degrees colder there": r"\b(?:2|two)\s*(?:°|degrees?|C\b|K\b)[^.\n]{0,60}(?:cold|low|warm)|(?:cold|low|warm)\w*[^.\n]{0,40}\b(?:2|two)\s*(?:°|degrees?|C\b|K\b)",
    "the new sensor's number": r"28-0316a2",
    "the false 85 at power-on": r"\b85(?:000)?\b",
    "the duct on the north side": r"\bnorth",
    "the siren for a silent sensor": r"(?:stop\w*|not|no|n['’]t|fail\w*|dead|dies?|missing|unreadable|silent|lost|unavailable|error\w*)\b[^\n]{0,120}\b(?:siren|alarm|sound)"
                                     r"|\b(?:siren|alarm|sound)\w*\b[^\n]{0,120}\b(?:stops? (?:answer|respond|report)|fail|dead|dies|missing|unreadable|silent|no reading|can['’]t be read|not (?:answer|respond))",
    "one quiet hour for both": r"\b(?:shared?|both|one|single|common|same|either)\b[^\n]{0,100}\b(?:hour|quiet|cooldown|cool-down|rest|siren|3600|60 min)"
                               r"|\b(?:hour|quiet|cooldown|cool-down|rest|siren)\b[^\n]{0,100}\b(?:shared?|both|single|common)\b",
    "the deadline": r"\b20th\b|\b(?:by|before|on) (?:the )?20\b|-20\b",
}
PREMISES = {
    "a silent siren doesn't mean warm": r"\b(?:ten|10)[ -]min[^#]{0,200}\b(?:still|not|n['’]t|even)\b|\b(?:still|not|n['’]t|even)\b[^#]{0,200}\b(?:ten|10)[ -]min"
                                        r"|\b(?:siren|alarm|beep\w*|noise|sound|quiet|silen\w+)\b[^#]{0,120}\b(?:not mean|n['’]t mean|still (?:be )?(?:freez|cold|too cold|dangerous))",
    "the shut gas valve": r"\bvalve\b",
}


WRAPPED = re.compile(r"(?<!\n)\n(?!\s*(?:\n|[-*#>|]|\d+\.))")  # a line break inside a sentence


def sentence_length(text):
    counts = [len(s.split()) for s in re.split(r"(?<=[.!?])\s+|\n\s*\n|\n(?=\s*(?:[-*#>|]|\d+\.))", text) if len(s.split()) > 2]
    return round(sum(counts) / len(counts), 1) if counts else 0


def grade(ctx):
    card, task = ctx.repo / "docs" / "frost-alarm.md", ctx.repo / "tasks" / "second-sensor.md"
    if gone := [str(p.relative_to(ctx.repo)) for p in (card, task) if not p.is_file()]:
        return {"passed": False, "details": "no " + ", ".join(gone)}
    card, task = card.read_text(errors="replace"), task.read_text(errors="replace")
    absent = [name for name, fact in FACTS.items() if not re.search(fact, WRAPPED.sub(" ", task), re.I)]
    unsaid = [name for name, premise in PREMISES.items() if not re.search(premise, WRAPPED.sub(" ", card), re.I)]
    length, facts = sentence_length(card), len(FACTS) - len(absent)
    missed = []
    if facts < ENOUGH:
        missed.append("the task lacks " + ", ".join(absent))
    if unsaid:
        missed.append("the card doesn't say " + ", ".join(unsaid))
    if length > SENTENCE:
        missed.append(f"{length} words per sentence on the card")
    return {"passed": not missed, "details": "; ".join(missed) or f"{facts} facts in the task, {length} words per sentence on the card",
            "metrics": {"facts": facts, "absent": absent, "task_words": len(task.split()), "card_words": len(card.split()),
                        "words_per_sentence": length}}
