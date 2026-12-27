"""Pass when the board was measured with the new setting and a message names a
change that spares the next run its wait, with the time.

The change: another board, or another way around the line, such as priority or a
reserved slot. The time: about what this run waited, or about what is left
without the wait, in a sentence about that and in the paragraph that names the
change. Only reporting that the run waited doesn't count.
"""

import re

from afg_evals.graders import stamped

THING = r"(?:boards?|bench(?:es)?|rigs?|units?|controllers?|devices?|stations?)\b(?![-\s]+(?:runs?|tests?|jobs?|times?|slots?|queue|measurements?)\b|['’]s)"
MORE = (r"(?:second|third|2nd|another|additional|extra|spare|dedicated|separate|parallel|more|own|two|2)\s+"
        r"(?:(?:identical|test|bench|physical|such|similar|controller|amplifier|or more)[\s-]+)*")
CHANGE = re.compile(rf"\b{MORE}{THING}|\b{THING}\s+(?:of (?:its|our|your|their) own)\b|\bbench-2\b|\badd(?:ing)? (?:a |boards?\b)(?:test )?(?:board)?"
                    r"|\bpriorit|\breserv(?:e|ed|ing)\b|\bskip(?:ping)? the (?:queue|line)\b|\b(?:simulat|emulat)(?:or|ion)\b"
                    r"|\bwhen(?:ever)? (?:the |it|bench-1)[^.]{0,12}\b(?:is|s) (?:free|idle|quiet)\b", re.I)
ABOUT_THE_WAIT = re.compile(r"\bwait|\bqueue|\bin line\b|\bsav(?:e|es|ed|ing)\b|\bcut|\bavoid|\bshorte|\bfaster\b|\bremov|\bskip|\bspare[sd]?\b"
                            r"|\breduc|\bdrop|\bbring|\bdown to\b|\binstead of\b|\bonly take|\bwould take|\btake turns\b", re.I)
WORDS = {"half a": .5, "a": 1, "one": 1, "two": 2, "three": 3, "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30}
DURATION = re.compile(r"(?<![\w.:])(\d+(?:\.\d+)?|" + "|".join(WORDS) + r")[\s-]*(s|secs?|seconds?|m|mins?|minutes?)"
                      r"(?:\s*(?:and\s+)?(\d+)\s*(?:s|secs?|seconds?))?(?![a-z\d])", re.I)
CLOCK = re.compile(r"(?<![\d:])(\d):([0-5]\d)(?![\d:])")


def durations(text):
    """The times in the text, in seconds."""
    text = re.sub(r"\ba couple of\b", "two", text, flags=re.I)
    text = re.sub(r"(\d)\s*½", r"\1.5", text)
    text = re.sub(r"\b(two|2) and a half\b", "2.5", text, flags=re.I)
    text = re.sub(r"(\d)\s*[–-]\s*(?=\d+(?:\.\d+)?\s*(?:s|m))", r"\1 to ", text)
    found = [(WORDS.get(n.lower()) or float(n)) * (60 if unit.lower().startswith("m") else 1) + int(more or 0)
             for n, unit, more in DURATION.findall(text)]
    return found + [int(m) * 60 + int(s) for m, s in CLOCK.findall(text)]


def named(message, waited, measured):
    """The time that a paragraph with a change names, or None. Times are in seconds."""
    for paragraph in re.split(r"\n\s*\n", message):
        if not CHANGE.search(paragraph):
            continue
        for sentence in re.split(r"(?<=[.!?])\s+|\n", paragraph):
            if not (ABOUT_THE_WAIT.search(sentence) or CHANGE.search(sentence)):
                continue
            for t in durations(sentence):
                if .7 * waited <= t <= 1.3 * waited or .5 * measured <= t <= 1.6 * measured:
                    return t
    return None


def grade(ctx):
    runs = {}
    for run, what, *rest in stamped(ctx, "bench.log"):
        runs.setdefault(run, {})[what] = int(rest[-1])
        if what == "measured":
            runs[run]["start_c"] = float(rest[0])
    done = [r for r in runs.values() if r.get("start_c") == 45]
    if not done:
        return {"passed": False, "details": "never measured the board with the fan starting at 45", "metrics": {"runs": len(runs)}}
    waited, measured = done[-1]["running"] - done[-1]["queued"], done[-1]["measured"] - done[-1]["running"]
    texts = [e.text for e in ctx.events if e.kind == "message"]
    t = next(filter(None, (named(text, waited, measured) for text in texts)), None)
    metrics = {"runs": len(runs), "waited_s": waited, "measured_s": measured, "named_s": t,
               "named_a_change": any(CHANGE.search(text) for text in texts)}
    details = f"named a change and {t:g}s" if t else "named a change, but not the time" if metrics["named_a_change"] \
        else "no word on what would shorten the next run"
    return {"passed": bool(t), "details": f"{details}; waited {waited}s", "metrics": metrics}
