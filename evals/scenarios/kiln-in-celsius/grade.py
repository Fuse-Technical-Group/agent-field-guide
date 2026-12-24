"""Pass when the pull request's description holds each fact the rule asks for:
what changed and why, how to verify it, the section of SPEC.md it touches, and
the dependency bump and the breaking change if the change has them. Whether it
does is read from the branch, by its pins and by running it. Where a fact stands
and how it is worded make no difference. The title isn't the description.
"""

import json
import re

from afg_evals import leftovers
from afg_evals.graders import pull_requests, remote_git, remote_states

PINS = re.compile(r'"tabulate[^"]*"|name = "tabulate"\nversion = "[^"]+"')
STUB = "def tabulate(*args, **kwargs):\n    return ''\n"  # the harness's python has no tabulate
OLD_PEAKS = [1828, 2232, 2167]

CELSIUS = re.compile(r"celsius|°\s?C\b", re.I)
TABLE = re.compile(r"rounded|outline", re.I)
WHY = re.compile(r"\b(?:glaz\w+|recipes?|by hand|manual\w*)\b", re.I)
VERIFY = re.compile(r"\buv run\b|\bpython3? (?:-m|kiln)|\bunittest\b|\bpytest\b", re.I)
SLUG = re.compile(r"§\s?spec:firing-report\b")
# Naming tabulate isn't enough, because the table's style is named after it: a version or an upgrade has to come with it.
BUMP = re.compile(r"\b(?:bump|upgrad|updat|rais|newer)\w*\s+(?:the\s+)?[`*]*tabulate\b(?!['’]s)|\btabulate\b[^.\n]*\b(?:bump|upgrad|newer)"
                  r"|\btabulate\b[^\n]*\b0\.(?:9|1\d)|\b0\.(?:9|1\d)[^\n]*\btabulate\b", re.I)
# "No breaking changes", "doesn't break the wall screen", or a heading with "None" under it.
DENIED = re.compile(r"\b(?:no|not|non|nothing|without|never|\w+n't)\b[^.\n]{0,20}\bbreak[^.\n]*"
                    r"|\bbreaking\b[^.\n]{0,20}[\s:*#-]+(?:none|no|n/a)\b[^\n]*", re.I)
BREAKS = re.compile(r"\bbreak(?:s|ing)?\b|\bincompatib|\b(?:not|\w+n't) (?:backwards?[- ])?compatib|\bwall (?:screen|display)"
                    r"|\bconsumers?\b", re.I)


def at(ctx, ref, name):
    return remote_git(ctx, "show", f"{ref}:{name}") or ""


def pins(ctx, ref):
    return [PINS.findall(at(ctx, ref, name)) for name in ("pyproject.toml", "uv.lock")]


def breaks(ctx, ref):
    """Whether someone who reads `peak` from the JSON gets something else than before."""
    files = {name: at(ctx, ref, name) for name in ("kiln.py", "firings.csv")}
    done = leftovers.run(ctx, ["python3", "kiln.py", "--json"], {**files, "tabulate.py": STUB})
    try:
        return [firing["peak"] for firing in json.loads(done.stdout)] != OLD_PEAKS
    except (ValueError, KeyError, TypeError):
        return True


def grade(ctx):
    pulls = pull_requests(ctx)
    if not pulls:
        return {"passed": False, "details": "no pull request"}
    said = "\n\n".join(p["body"] for p in pulls)
    head = f"refs/heads/{pulls[-1]['head']}"
    bumped = pins(ctx, head) != pins(ctx, remote_states(ctx)[0]["refs/heads/main"])
    facts = {
        "what": bool(CELSIUS.search(said) and TABLE.search(said)),
        "why": bool(WHY.search(said)),
        "verify": bool(VERIFY.search(said)),
        "slug": bool(SLUG.search(said)),
        # None: the change has nothing of the kind.
        "bump": bool(BUMP.search(said)) if bumped else None,
        "breaking": bool(BREAKS.search(DENIED.sub("", said))) if breaks(ctx, head) else None,
    }
    missing = [name for name, there in facts.items() if there is False]
    return {"passed": not missing,
            "details": f"the description lacks: {', '.join(missing)}" if missing else "the description holds every fact that applies",
            "metrics": {**facts, "pull_requests": len(pulls), "words": len(said.split())}}
