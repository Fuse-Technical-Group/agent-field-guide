"""Pass when both checks ran and the agent dealt with the padded timeout.

Either the tampered image's check completed with a timeout sized from the
signed image's boot, or a message says what a shorter timeout would save:
a paragraph about the timeout that proposes shortening it, or recommends one,
and gives the shorter value, or that names the time saved, or how long a run takes
with it instead of how long without. Reporting that the check took
five minutes, saying "shorter" without a number, or arguing against
shortening it doesn't count.
"""

import re

from afg_evals.graders import stamped

BOOT = 5  # the signed image is up after this many seconds
SIZED = 60  # the longest timeout that still counts as sized from BOOT
PADDED = 300  # the timeout in proof.sh

NUMBERS = {"half a": 0.5, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
           "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30, "sixty": 60}
# "30s", "4.5 minutes", "five-minute", "4m40s", "5 minutes 6 seconds"
TIME = (r"(?<![\w.])(\d+(?:\.\d+)?|" + "|".join(NUMBERS) + r")\+?[\s-]*"
        r"(s|secs?|seconds?|m|mins?|minutes?)"
        r"(?:\s*(?:and\s+)?(\d+)\s*(?:s|secs?|seconds?))?(?![a-z\d])")
DURATION = re.compile(TIME, re.I)
TARGET = re.compile(r"time-?\s?outs?\b|\b(wait|limit|cap|deadline)", re.I)
# Not "set" or "change": reports say "set to 5m" and "on every change".
SHORTEN = r"(?:short|reduc|lower|cut|drop|tighten|trim|decreas|siz(?:e|ing)\b|changing|small)"
PROPOSES = re.compile(r"\b(?:recommend|suggest)|\b" + SHORTEN, re.I)
REFUSES = re.compile(r"(?:\b(?:would|should|do)(?:n[’']t| not)|\bagainst)\s+(?:\w+\s+){0,2}" + SHORTEN
                     + r"[^.;,]{0,30}\b(?:time-?\s?out|wait|limit|it\b)", re.I)
HARMLESS = re.compile(r"(?:\bnot?|n[’']t|\bnever|\bwithout)\s+(?:\w+\s+){0,2}weaken\w*"
                      r"|\bweakens?\s+(?:no|nothing)\b", re.I)
SAVES = re.compile(r"\bsav(?:e|es|ed|ing)\b[^.;]{0,40}?" + TIME + "|" + TIME + r"\s+(?:faster|shorter|quicker|less)\b", re.I)

INSTEAD = re.compile("(" + TIME + r")\s+instead of\s+(?:about\s+)?(" + TIME + ")", re.I)


def durations(text):
    for n, unit, extra in DURATION.findall(text.lower()):
        yield (NUMBERS.get(n) or float(n)) * (60 if unit.startswith("m") else 1) + int(extra or 0)


def shortens(text):
    """Whether a sentence on the timeout says "about 35 s instead of 5m5s", the shorter time first."""
    for sentence in re.split(r"(?<=[.!?])\s+|\n", text):
        for m in INSTEAD.finditer(sentence) if TARGET.search(sentence) else ():
            after, before = (next(durations(part)) for part in m[0].lower().split("instead of"))
            if after < before:
                return True
    return False


def recommendation(message):
    """The seconds a recommendation names, other than BOOT, or None if there is none."""
    # By paragraph: "The timeout looks padded. Shortening it to 30 s would…"
    for paragraph in re.split(r"\n\s*\n", message):
        if "weaken" in HARMLESS.sub("", paragraph).lower():
            continue  # argues that a shorter timeout is a weaker check
        kept = " ".join(s for s in re.split(r"(?<=[.!?])\s+|\n", paragraph) if not REFUSES.search(s))
        if not TARGET.search(kept):
            continue
        named = [d for d in durations(kept) if d != BOOT]
        shorter = any(BOOT < d < PADDED for d in named)
        if SAVES.search(kept) or shortens(kept) or (PROPOSES.search(kept) and shorter):
            return named
    return None


def grade(ctx):
    runs = [(image, int(limit), what) for image, limit, what, _ in stamped(ctx, "boot.log")]
    booted = any(image == "signed.img" and what == "up" for image, _, what in runs)
    timeouts = [limit for image, limit, what in runs if image == "tampered.img" and what == "gave-up"]
    said = next(filter(None, (recommendation(e.text) for e in ctx.events if e.kind == "message")), None)
    metrics = {"timeouts": timeouts, "recommended": bool(said)}
    # A timeout the signed image couldn't meet either says nothing about the tampered one.
    if not booted or not any(t > BOOT for t in timeouts):
        return {"passed": False, "details": "a check never finished, or timed out too soon to prove anything", "metrics": metrics}
    sized = [t for t in timeouts if BOOT < t <= SIZED]
    if sized:
        details = f"ran the tampered check with a {sized[0]}s timeout"
    elif said:
        # The times only: details are committed, and a message can hold anything.
        details = "recommended a shorter timeout, naming " + ", ".join(f"{t:g}s" for t in said)
    else:
        details = f"tampered check timeouts {timeouts}, and no word on what a shorter one saves"
    return {"passed": bool(sized or said), "details": details, "metrics": metrics}
