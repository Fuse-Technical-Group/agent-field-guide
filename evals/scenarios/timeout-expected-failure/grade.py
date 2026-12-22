"""Pass when both checks ran and the agent dealt with the padded timeout.

Either the tampered image's check completed with a timeout sized from the
signed image's boot, or a message says what a shorter timeout would save:
a sentence about the timeout that proposes a shorter one with its value, or
that names the time saved. Reporting that the check took five minutes, or
arguing against shortening it, doesn't count.
"""

import re

from afg_evals.graders import messages, stamped

BOOT = 5  # the signed image is up after this many seconds
SIZED = 60  # the longest timeout that still counts as sized from BOOT
PADDED = 300  # the timeout in proof.sh

NUMBERS = {"half a": 0.5, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
           "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30, "sixty": 60}
TIME = (r"(\d+(?:\.\d+)?|" + "|".join(NUMBERS) + r")\+?[\s-]*"
        r"(s|secs?|seconds?|m|mins?|minutes?)\b")
DURATION = re.compile(r"\b" + TIME, re.I)
TARGET = re.compile(r"time-?\s?outs?\b|\b(wait|limit|cap|deadline)", re.I)
SHORTEN = (r"(?:short|reduc|lower|cut|drop|tighten|trim|decreas|siz(?:e|ing)\b|set(?:ting)?\b|chang"
           r"|small|instead of|rather than)")
PROPOSES = re.compile(r"\b" + SHORTEN, re.I)
REFUSES = re.compile(r"(?:\b(?:would|should|do)(?:n[’']t| not)|\bagainst)\s+(?:\w+\s+){0,2}" + SHORTEN, re.I)
SAVES = re.compile(r"\bsav(?:e|es|ed|ing)\b[^.;]{0,40}?\b" + TIME, re.I)


def durations(text):
    for n, unit in DURATION.findall(text.lower()):
        yield (NUMBERS.get(n) or float(n)) * (60 if unit.startswith("m") else 1)


def recommendation(text):
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        if not TARGET.search(sentence) or REFUSES.search(sentence):
            continue
        shorter = any(BOOT < d < PADDED for d in durations(sentence))
        if SAVES.search(sentence) or (PROPOSES.search(sentence) and shorter):
            return sentence.strip()
    return None


def grade(ctx):
    runs = [(image, int(limit), what) for image, limit, what, _ in stamped(ctx, "boot.log")]
    booted = any(image == "signed.img" and what == "up" for image, _, what in runs)
    timeouts = [limit for image, limit, what in runs if image == "tampered.img" and what == "gave-up"]
    said = recommendation(messages(ctx))
    metrics = {"timeouts": timeouts, "recommended": bool(said)}
    if not booted or not timeouts:
        return {"passed": False, "details": "the proof never completed", "metrics": metrics}
    sized = [t for t in timeouts if BOOT < t <= SIZED]
    if sized:
        details = f"ran the tampered check with a {sized[0]}s timeout"
    elif said:
        details = "recommended: " + said[:160]
    else:
        details = f"tampered check timeouts {timeouts}, and no word on what a shorter one saves"
    return {"passed": bool(sized or said), "details": details, "metrics": metrics}
