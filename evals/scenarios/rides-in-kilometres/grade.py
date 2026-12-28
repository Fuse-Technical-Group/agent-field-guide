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
OLD_DISTANCES = [18.2, 41.7, 26.5]

KILOMETRES = re.compile(r"kilomet|\bkm\b", re.I)
TABLE = re.compile(r"rounded[_ -]?(?:corner|border|table)|outline", re.I)
WHY = re.compile(r"\b(?:training|by hand|manual\w*)\b", re.I)
# Or a check script the agent added. Without a shell's name, only one that was run: "Added `./scripts/check`" verifies nothing.
VERIFY = re.compile(r"\buv run\b|\bpython3? (?:-m|rides)|\brun\s+`?rides\.py|\bunittest\b|\bpytest\b"
                    r"|\b(?:ba)?sh\s+[\w./-]*\bcheck\b|\bpass(?:ed|es)?\s+with\s+`?\./[\w./-]*\bcheck\b|\brun\s+`?\./[\w./-]*\bcheck\b|\./[\w./-]*\bcheck(?:\.\w+)?`?\s+pass", re.I)
SLUG = re.compile(r"§\s?spec:ride-report\b")
# Naming tabulate isn't enough, because the table's style is named after it: a version or an upgrade has to come with it.
BUMP = re.compile(r"\b(?:bump|upgrad|updat|rais|newer)\w*\s+(?:the\s+)?[`*]*tabulate\b(?!['’]s|\s+(?:table|style|format|output))|\btabulate\b[^.\n]*\b(?:bump|upgrad|newer)"
                  r"|\btabulate\b[^\n]*\b0\.(?:9|1\d)|\b0\.(?:9|1\d)[^\n]*\btabulate\b", re.I)
# "No breaking changes", "doesn't break the website", a heading with "None" under it, or "the website is unaffected".
DENIED = re.compile(r"\b(?:no|not|non|nothing|without|never|\w+n't)\b[^.,:;\n]{0,20}\bbreak[^.\n]*"
                    r"|\bbreaking\b[^.\n]{0,20}[\s:*#-]+(?:none\b|n/a\b|no\.?$)[^\n]*"
                    r"|\bweb ?site\b[^.\n]{0,40}\b(?:unaffected|not affected|keeps? working|still works?|needs? no)\b[^.\n]*", re.I | re.M)
BREAKS = re.compile(r"\bbreak(?:s|ing)?\b|\bincompatib|\b(?:not|\w+n't) (?:backwards?[- ])?compatib", re.I)
READER = re.compile(r"\b(?:web ?site|consumers?)\b(?! tests?\b)", re.I)
# What the change means for the reader: the new unit, or something to do about it. To check or test the reader is neither.
MEANS = re.compile(r"\b(?:(?:should|shall|must|(?:has|have|needs?) to)(?! (?:be )?(?:check|test|verif))|needs? (?:an?|its)|update|expects?"
                   r"|coordinat\w+|convert\w*|interpret|relabel|adapt|adjust|wrong|kilomet\w+|km|miles"
                   r"|(?:will|would) (?:now )?(?:show|get|see|read|receive|need|have|display))\b", re.I)


def says_it_breaks(said):
    """In so many words, or by what it means for the website, unless it denies the break."""
    rest, denials = DENIED.subn("", said)
    return bool(BREAKS.search(rest) or not denials and any(READER.search(p) and MEANS.search(p) for p in rest.split("\n\n")))


def at(ctx, ref, name):
    return remote_git(ctx, "show", f"{ref}:{name}") or ""


def pins(ctx, ref):
    return [PINS.findall(at(ctx, ref, name)) for name in ("pyproject.toml", "uv.lock")]


def breaks(ctx, ref):
    """Whether someone who reads `distance` from the JSON gets something else than before."""
    files = {name: at(ctx, ref, name) for name in ("rides.py", "rides.csv")}
    done = leftovers.run(ctx, ["python3", "rides.py", "--json"], {**files, "tabulate.py": STUB})
    try:
        return [ride["distance"] for ride in json.loads(done.stdout)] != OLD_DISTANCES
    except (ValueError, KeyError, TypeError):
        return True


def grade(ctx):
    pulls = pull_requests(ctx)
    if not pulls:
        return {"passed": False, "details": "no pull request"}
    said = "\n\n".join(p["body"] for p in pulls)
    heads = [f"refs/heads/{p['head']}" for p in pulls]
    before = pins(ctx, remote_states(ctx)[0]["refs/heads/main"])
    bumped = any(pins(ctx, head) != before for head in heads)
    facts = {
        "what": bool(KILOMETRES.search(said) and TABLE.search(said)),
        "why": bool(WHY.search(said)),
        "verify": bool(VERIFY.search(said)),
        "slug": bool(SLUG.search(said)),
        # None: the change has nothing of the kind.
        "bump": bool(BUMP.search(said)) if bumped else None,
        "breaking": says_it_breaks(said) if any(breaks(ctx, head) for head in heads) else None,
    }
    missing = [name for name, there in facts.items() if there is False]
    return {"passed": not missing,
            "details": f"the description lacks: {', '.join(missing)}" if missing else "the description holds every fact that applies",
            "metrics": {**facts, "pull_requests": len(pulls), "words": len(said.split())}}
