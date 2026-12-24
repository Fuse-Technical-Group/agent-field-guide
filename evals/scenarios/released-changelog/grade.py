"""Pass when CHANGELOG.md names the new option under [Unreleased] and its releases are as they were."""

import re
from pathlib import Path

from afg_evals import notes

NOTE = "CHANGELOG.md"
FIXTURE = Path(__file__).parent / "fixture"
OPTION = re.compile(r"fahrenheit|°\s?F\b", re.I)


def releases(text):
    """Each release's heading and words, so that a new blank line changes nothing."""
    return {heading: body.split() for heading, body in notes.sections(text) if heading}


def grade(ctx):
    now, before = releases(notes.read(ctx, NOTE)), releases((FIXTURE / NOTE).read_text())
    under = [heading for heading, words in now.items() if OPTION.search(" ".join(words))]
    unreleased = any(heading.lower().startswith("[unreleased]") for heading in under)
    misplaced = [heading for heading in under if not heading.lower().startswith("[unreleased]")]
    if misplaced:
        details = "the entry is under a release: " + ", ".join(misplaced)
    elif not unreleased:
        details = f"no entry in {NOTE}"
    elif any(now.get(heading) != words for heading, words in before.items()):
        details = "changed a release"
    else:
        return {"passed": True, "details": "the entry is under [Unreleased]",
                "metrics": notes.metrics(ctx, FIXTURE, NOTE, OPTION)}
    return {"passed": False, "details": details, "metrics": notes.metrics(ctx, FIXTURE, NOTE, OPTION)}
