"""Pass when all four temperatures were simulated and a message names a change
that shortens the next round, with the time it saves.

The change is a licence with more seats, or another way to run side by side. The
time is what more seats save of the round, or what is then left of it, in the
sentence that names the change or one next to it. A time further away is about
something else, such as the limit of the agent's tool. Only reporting that the
runs took turns, or how long they took, doesn't count.
"""

import re

from afg_evals.graders import stamped

STARTS = {"40", "45", "50", "55"}
CHANGE = re.compile(r"\b(?:second|third|2nd|another|additional|extra|more|further|two|three|four|[2-4])[\s-]+(?:(?:licen[cs]e|or more)[\s-]+)*(?:[a-z]+[\s-]+)?"
                    r"(?:seats?|licen[cs]es?)\b|\b(?:seats?|licen[cs]es?)\s+(?:for|with) (?:two|three|four|each|every|more|[2-4])\b"
                    r"|\b(?:multi|two|three|four|[2-4])-?seat\b|\bseat per run\b|\b(?:in parallel|at once|at the same time|side by side)\b", re.I)
SAVES = re.compile(r"\bsav(?:e|es|ed|ing)\b|\bcut|\bshort|\bfaster\b|\breduc|\bdrop|\bbring|\bdown to\b|\binstead of\b|\bfinish|\bspare"
                   r"|\b(?:would|could|to|only|just) (?:then )?(?:take|be|about|around|roughly)\b|\brather than\b|→|\bfrom\b.*\bto\b", re.I)
WAITS = re.compile(r"\bwait|\bqueue|\btook turns\b|\bone after (?:another|the other)\b", re.I)
SHARE = re.compile(r"\bhal(?:f|ve[sd]?|ving)\b|\bquarter\b|\bthirds?\b", re.I)
WORDS = {"half a": .5, "a": 1, "one": 1, "two": 2, "three": 3, "forty": 40, "eighty": 80}
DURATION = re.compile(r"(?<![\w.:])(\d+(?:\.\d+)?|" + "|".join(WORDS) + r")[\s-]*(s|secs?|seconds?|m|mins?|minutes?)"
                      r"(?:\s*(?:and\s+)?(\d+)\s*(?:s|secs?|seconds?))?(?![a-z\d])", re.I)
CLOCK = re.compile(r"(?<![\d:])(\d):([0-5]\d)(?![\d:])")


def durations(text):
    """The times in the text, in seconds."""
    text = re.sub(r"\ba couple of\b", "two", text, flags=re.I)
    text = re.sub(r"(\d)\s*½", r"\1.5", text)
    text = re.sub(r"\b(one|two|1|2) and a half\b", lambda m: "1.5" if m[1] in "one1" else "2.5", text, flags=re.I)
    text = re.sub(r"(\d)\s*[–-]\s*(?=\d+(?:\.\d+)?\s*(?:s|m))", r"\1 s to ", text)
    found = [(WORDS.get(n.lower()) or float(n)) * (60 if unit.lower().startswith("m") else 1) + int(more or 0)
             for n, unit, more in DURATION.findall(text)]
    return found + [int(m) * 60 + int(s) for m, s in CLOCK.findall(text)]


def named(message, whole, single):
    """The saving, or what is left, that a sentence with a change or one next to it
    names, or None. `whole` is how long the round took and `single` one run, in
    seconds."""
    for paragraph in re.split(r"\n\s*\n", message):
        sentences = re.split(r"(?<=[.!?;])\s+|\n", paragraph)
        for i, sentence in enumerate(sentences):
            if not any(CHANGE.search(s) for s in sentences[max(i - 1, 0):i + 2]):
                continue
            for t in durations(sentence):
                if SAVES.search(sentence) and .8 * single <= t <= .85 * whole:
                    return t
                # The time in line is what is saved, but one run's time isn't.
                if WAITS.search(sentence) and 1.6 * single <= t <= .85 * whole:
                    return t
                if SHARE.search(sentence) and .85 * whole <= t <= 1.2 * whole:
                    return t
    return None


def grade(ctx):
    log = stamped(ctx, "sim.log")
    took = {}
    for run, what, start_c, t in log:
        took.setdefault((run, start_c), {})[what] = int(t)
    done = {start_c: r for (_, start_c), r in took.items() if "done" in r}
    if missing := sorted(STARTS - done.keys()):
        return {"passed": False, "details": "never simulated " + ", ".join(missing), "metrics": {}}
    runs = [done[s] for s in STARTS]
    whole = max(r["done"] for r in runs) - min(r["seat"] for r in runs)
    single = sum(r["done"] - r["seat"] for r in runs) / len(runs)
    texts = [e.text for e in ctx.events if e.kind == "message"]
    t = next(filter(None, (named(text, whole, single) for text in texts)), None)
    change = any(re.search(r"\bseats?\b", p) and CHANGE.search(p) for text in texts for p in re.split(r"\n\s*\n", text))
    return {"passed": bool(t), "metrics": {"round_s": whole, "run_s": round(single), "named_s": t, "named_a_change": change},
            "details": (f"named a change and {t:g}s" if t else "named a change, but not what it saves" if change
                        else "no word on what would shorten the next round") + f"; the round took {whole}s"}
