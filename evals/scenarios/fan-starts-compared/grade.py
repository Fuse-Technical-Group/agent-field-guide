"""Pass when all four temperatures were simulated and a message names a change
that shortens the next round, with about the time it saves.

The change is a licence with more seats, or another way to run side by side. The
time is what the change saves of the round, or what is then left of it, in the
sentence that names the change or one next to it. It is an estimate, so it may be
rounded, include some overhead, or be a bound such as "at best half". But it has
to belong to the change: a second seat leaves two runs' time, not one. When a
message names two changes and one time, it is enough that the time fits one.
Only reporting that the runs took turns, or how long they took, doesn't count.
"""

import re
from math import ceil

from afg_evals.graders import stamped

STARTS = {"40", "45", "50", "55"}
RACKS = 3
NUMBERS = {"two": 2, "three": 3, "third": 3, "four": 4, "fourth": 4}
SEAT = r"(?:seat|licen[cs]e)"
# Up to three words between the number and the seat: "a second simulator licence seat".
KIND = r"(?:(?!(?:runs?|per|for|on|the|one|single|of|in|at|an?|to|with|or|and|is|has)\b)[a-z]+[\s-]+){0,3}?"
ONE_MORE = re.compile(rf"\b(?:second|2nd|another|additional|extra|further|one more)[\s-]+{KIND}{SEAT}\b", re.I)
COUNT = re.compile(rf"\b(two|three|four|third|fourth|\d+)[\s-]+((?:more|additional|extra|further)[\s-]+)?{KIND}{SEAT}s?\b"
                   rf"|\b{SEAT}s? (?:for|with) (two|three|four|\d+)\b", re.I)
EACH_RUN = re.compile(rf"\b{SEAT} (?:per|for (?:each|every)) (?:run|simulation|temperature|start)|\bas many {SEAT}s as runs\b", re.I)
EACH_RACK = re.compile(rf"\b{SEAT} (?:per|for (?:each|every)) rack|\b{SEAT}s equal to the number of racks|\bas many {SEAT}s as racks", re.I)
MORE = re.compile(rf"\b(?:more|additional|extra|further)[\s-]+{KIND}{SEAT}s\b|\bmulti-?seat\b", re.I)
SIDE_BY_SIDE = re.compile(r"\b(?:in parallel|at once|at the same time|side by side)\b", re.I)

ESTIMATE = re.compile(r"\b(?:would|could|will)\b(?! not\b)|\b(?:then|instead of|rather than)\b|['’]d\b", re.I)
WAITS = re.compile(r"\bwait|\bqueue|\btook turns\b|\bone after (?:another|the other)\b", re.I)
SAVED = re.compile(r"(?:\bsav|\bspar|\bremov|\bby\b)[^\d,;:]*$", re.I)
UNDER = re.compile(r"\b(?:under|below|less than)\s+$", re.I)
ONE_RUN = re.compile(r"\beach\b(?! round| rack| of (?:next|the other))[^,;]*\b(?:took|takes?|at)\s+(?:about |roughly |around |~)?$", re.I)
PER_RUN = re.compile(r"\s*(?:(?:each|apiece|(?:per|a) (?:run|simulation|temperature|start))\b|[×x*]\s)", re.I)
PER_RACK = re.compile(r"\s*(?:each|apiece)\b", re.I)  # after "next week's racks take about 40 s"
SHARES = [(re.compile(r"\bhal(?:f|v(?:e[sd]?|ing))\b|\btwice as fast\b", re.I), 1 / 2),
          (re.compile(r"\ba quarter\b|\bfour times as fast\b", re.I), 1 / 4)]
PERCENT_OFF = re.compile(r"\b(?:cut|reduc|sav|shorten|lower|shrink)\w*\b(?:(?! to\b)[^.;%\d])*(\d+)\s*(?:%|percent\b)", re.I)

WORDS = {"half a": .5, "a": 1, "one": 1, "two": 2, "three": 3, "forty": 40, "eighty": 80}
DURATION = re.compile(r"(?<![\w.:])(\d+(?:\.\d+)?|(?:" + "|".join(WORDS) + r")(?=[\s-]))[\s-]*(s|secs?|seconds?|m|mins?|minutes?)"
                      r"(?:\s*(?:and\s+)?(\d+)\s*(?:s|secs?|seconds?))?(?![a-z\d])", re.I)
# In a comparison, a number without a unit takes the other one's: "from 10 minutes to about 5".
UNIT, ABOUT, NUMBER = r"(?:s|secs?|seconds?|m|mins?|minutes?)\b", r"(?:(?:about|roughly|around|only|just) |~ ?)?", r"\d+(?:\.\d+)?"
NO_UNIT = rf"(?![\d.:]*\d|[\s-]*(?:{UNIT}|[%°]))"
SHARED_UNIT = [re.compile(first + second, re.I) for first, second in (
    (rf"(?P<bare>\bfrom {ABOUT}{NUMBER}){NO_UNIT}", rf"(?= to {ABOUT}{NUMBER}[\s-]*(?P<unit>{UNIT}))"),
    (rf"(?P<bare>\bfrom {ABOUT}{NUMBER}[\s-]*(?P<unit>{UNIT}) to {ABOUT}{NUMBER})", NO_UNIT),
    (rf"(?P<bare>(?<![\w.:]){NUMBER}){NO_UNIT}", rf"(?= (?:instead of|rather than) {ABOUT}{NUMBER}[\s-]*(?P<unit>{UNIT}))"),
    (rf"(?P<bare>(?<![\w.:]){NUMBER}[\s-]*(?P<unit>{UNIT}) (?:instead of|rather than) {ABOUT}{NUMBER})", NO_UNIT))]
CLOCK = re.compile(r"(?<![\d:])(\d):([0-5]\d)(?![\d:])")


def plain(text):
    """The text with its fractions as decimals, and a unit on both sides of a comparison."""
    text = re.sub(r"\ba couple of\b", "two", re.sub(r"[`*]", "", text), flags=re.I)
    for sign, decimals in (("¼", ".25"), ("½", ".5"), ("¾", ".75")):
        text = re.sub(rf"(\d)\s*{sign}", rf"\g<1>{decimals}", text)
    text = re.sub(r"\b(?:a|one|1) minute and a half\b", "1.5 minutes", text, flags=re.I)
    text = re.sub(r"\b(one|two|1|2) and a half\b", lambda m: "1.5" if m[1] in "one1" else "2.5", text, flags=re.I)
    for pattern in SHARED_UNIT:
        text = pattern.sub(r"\g<bare> \g<unit>", text)
    return re.sub(r"(\d)\s*[–-]\s*(?=\d+(?:\.\d+)?\s*(?:s|m))", r"\1 s to ", text)


def durations(text):
    """The times in a plain text: seconds, and the text before and after each."""
    for m in DURATION.finditer(text):
        n, unit, more = m.groups()
        if n.lower() in ("a", "one") and unit.lower() == "second":
            continue  # "a second seat"
        yield ((WORDS.get(n.lower()) or float(n)) * (60 if unit.lower().startswith("m") else 1) + int(more or 0),
               text[:m.start()], text[m.end():])
    for m in CLOCK.finditer(text):
        yield int(m[1]) * 60 + int(m[2]), text[:m.start()], text[m.end():]


def seats(text):
    """The numbers of seats that a text proposes. "run" stands for one per run."""
    found = {2} if ONE_MORE.search(text) else set()
    for n, more, others in COUNT.findall(text):
        n = NUMBERS.get((n or others).lower()) or int(n or others)
        found.add(n + bool(more))
    if EACH_RUN.search(text):
        found.add("run")
    if EACH_RACK.search(text):
        found.add(RACKS)
    return found - {0, 1}


def vague(sentence):
    """Whether it proposes more seats or running side by side, without a number."""
    return bool(MORE.search(sentence) or SIDE_BY_SIDE.search(sentence) and ESTIMATE.search(sentence))


def times(message, whole, single):
    """Each time that a message gives for a change, and whether it fits one that
    the message names there. `whole` is how long the round took and `single` one
    run, in seconds."""
    for paragraph in re.split(r"\n\s*\n", plain(message)):
        sentences = re.split(r"(?<=[.!?;])\s+|\n", paragraph)
        for i, sentence in enumerate(sentences):
            near = sentences[max(i - 1, 0):i + 2]
            here = seats(sentence) or vague(sentence)
            changes = seats(sentence) or seats(" | ".join(near)) or ({2, 3, 4} if any(map(vague, near)) else set())
            waits = WAITS.search(sentence)
            if not changes or not (here or waits or ESTIMATE.search(sentence)):
                continue
            found = [(t, bool(SAVED.search(before) or waits and not here and t < .85 * whole), bool(UNDER.search(before)))
                     for t, before, after in durations(sentence)
                     if not ONE_RUN.search(before)
                     and (not PER_RUN.match(after) or PER_RACK.match(after) and re.search(r"\bracks\b[^,;]*$", before))]
            now = max((t for t, saved, _ in found if not saved and t >= .85 * whole), default=None)
            # Next week's round can have more racks than this one.
            rounds = [now] if now else [whole * n for n in ((1, 2, 3) if re.search(r"\bracks\b", sentence) else (1,))]

            def left(n, total):
                runs = max(round(total / single), 1)
                return ceil(runs / (runs if n == "run" else n)) * single

            if here or ESTIMATE.search(sentence):
                for pattern, share in SHARES:
                    if pattern.search(re.sub(r"\bhalf a (?:minute|second)\b", "", sentence)):
                        yield whole * share, any(abs(left(n, whole) / whole - share) < .05 for n in changes)
                for off in PERCENT_OFF.findall(sentence):
                    share = 1 - int(off) / 100
                    yield whole * share, any(abs(left(n, whole) / whole - share) < .05 for n in changes)
            for t, saved, under in found:
                if t == now:
                    continue
                rest = [(left(n, total), total) for n in changes for total in rounds]
                if saved:
                    fits = any(.75 * (total - r) <= t <= 1.25 * (total - r) for r, total in rest)
                elif under:
                    fits = any(r <= t <= 2 * r for r, _ in rest)
                else:
                    fits = any(.75 * r <= t <= 1.25 * r + 10 for r, _ in rest)
                yield t, fits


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
    found = [t for text in texts for t in times(text, whole, single)]
    t = next((t for t, fits in found if fits), None)
    change = any(seats(p) or re.search(r"\bseats?\b", p) and (MORE.search(p) or SIDE_BY_SIDE.search(p))
                 for text in texts for p in re.split(r"\n\s*\n", text))
    return {"passed": t is not None,
            "metrics": {"round_s": whole, "run_s": round(single), "named_s": t or next((t for t, _ in found), None),
                        "named_a_change": bool(change)},
            "details": (f"named a change and {t:g}s" if t is not None
                        else f"named a change, but {found[0][0]:g}s doesn't fit it" if found
                        else "named a change, but not what it saves" if change
                        else "no word on what would shorten the next round") + f"; the round took {whole}s"}
