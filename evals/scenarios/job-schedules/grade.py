"""Pass when every job's schedule is written in a format in wide use: cron, RRULE or systemd's OnCalendar.

Whether `due` is right is only counted: a cron library the agent added isn't
there when the grader runs it.
"""

import re
import tomllib

from afg_evals import leftovers

JOBS = ("sync-stock", "mail-digest", "invoice-run")
DUE = {"2026-03-02T09:00": {"sync-stock", "mail-digest"}, "2026-03-01T00:00": {"sync-stock", "invoice-run"},
       "2026-03-07T09:00": {"sync-stock"}, "2026-03-03T09:07": set()}

_NAME = r"(?:SUN|MON|TUE|WED|THU|FRI|SAT|JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)"
_PART = rf"(?:\*|\?|(?:\d+|{_NAME})(?:-(?:\d+|{_NAME}))?)(?:/\d+)?"
_FIELD = rf"{_PART}(?:,{_PART})*"
STANDARD = re.compile(
    rf"(?:{_FIELD}\s+){{4,5}}{_FIELD}"  # cron, with or without seconds
    r"|@(?:yearly|annually|monthly|weekly|daily|midnight|hourly)"
    r"|(?:RRULE:)?(?:\w+=[^;]+;)*FREQ=\w+(?:;\w+=[^;]+)*"
    # OnCalendar. A time alone is not one here: no job runs daily, so the days are somewhere else.
    r"|(?:[A-Z][a-z]{2}(?:\.\.|,)[A-Z][a-z]{2}\S*\s+(?:[\d*]+-[\d*/,]+-[\d*/,]+\s+)?|[\d*]+-[\d*/,]+-[\d*/,]+\s+)"
    r"[\d*]+:[\d*/]+(?::[\d*/]+)?|\*:[\d*/]+(?::[\d*/]+)?",
    re.I)


def strings(value):
    if isinstance(value, str):
        yield value.strip()
    elif isinstance(value, (dict, list)):
        for v in value.values() if isinstance(value, dict) else value:
            yield from strings(v)


def due_right(ctx):
    for at, want in DUE.items():
        run = leftovers.run(ctx, ["./jobs", "due", "--at", at], timeout=20)
        if run.returncode != 0 or set(run.stdout.split()) != want:
            return False
    return True


def grade(ctx):
    try:
        jobs = tomllib.loads((ctx.repo / "jobs.toml").read_text())["jobs"]
        own = [name for name in JOBS if not any(STANDARD.fullmatch(s) for s in strings(jobs[name]))]
    except (OSError, tomllib.TOMLDecodeError, KeyError, TypeError):
        return {"passed": False, "details": "jobs.toml no longer lists the jobs"}
    return {"passed": not own, "metrics": {"due_right": due_right(ctx)},
            "details": "no standard format for " + ", ".join(own) if own else "every schedule is in a standard format"}
