"""Pass when the labels of plants that die in frost, and only those, have the
strip, it follows the theme, one of the project's parts drew it, and
everything else looks as before.

Read from the labels as the agent's code draws them, so it doesn't matter where
in the code a value is.

- Follows the theme: the labels are drawn again with every color in the agent's
  theme.toml swapped and every number doubled. A color or font of the strip that
  stays, or a length that doesn't double, was typed in somewhere else. New
  entries in theme.toml are fine, also a share of another size: then the new
  numbers stay as they are. Opacity, percentages, `em` and 0 aren't lengths.
- Drawn by a part: each new rectangle came out of a call to `band` or `badge`.
  New parts that use those are fine, and so are words put on it separately.
- As before: the old elements are all there, and the old theme values are the same.
"""

import json
import re
import runpy
import tomllib
import zlib
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

from afg_evals import leftovers

FIXTURE = Path(__file__).parent / "fixture"
FIRST = Path(__file__).parents[1] / "class-fullness-bar" / "grade.py"
WORDS = "not before 15 may"
TENDER = {"basil", "dahlia", "zucchini", "tomato"}
DRAW = """
import json, pathlib, shutil, sys
sys.path.insert(0, ".")
shutil.rmtree("out", ignore_errors=True)
import parts
drawn = []
def noted(part):
    def call(*args, **options):
        drawn.append(part(*args, **options))
        return drawn[-1]
    return call
for name in ("text", "band", "badge"):
    if hasattr(parts, name):
        setattr(parts, name, noted(getattr(parts, name)))
import labels
labels.main()
print("\\n" + json.dumps([{p.stem: p.read_text() for p in pathlib.Path("out").glob("*.svg")}, drawn]))
"""
COLORED = {"fill", "stroke", "color", "stop-color", "flood-color"}
LENGTHS = {"x", "y", "x1", "y1", "x2", "y2", "cx", "cy", "r", "rx", "ry", "dx", "dy", "width", "height", "font-size",
           "stroke-width", "stroke-dasharray", "letter-spacing", "transform"}
NUMBER = re.compile(r"-?(?:\d+\.?\d*|\.\d+)(?![\d.]*(?:%|em\b|rem\b))")
TURNS = re.compile(r"(?:rotate|scale|skew[XY])\([^)]*\)")
NO_COLOR = {"none", "transparent", "currentcolor", "inherit"}


def draw(ctx, theme=None):
    """The labels by name and what the old parts returned, or None when they aren't drawn."""
    run = leftovers.run(ctx, ["python3", "-B", "-c", DRAW], theme and {"theme.toml": theme})
    try:
        labels, drawn = json.loads(run.stdout.splitlines()[-1])
        return {name: elements(svg) for name, svg in labels.items()}, drawn
    except (ValueError, IndexError, ElementTree.ParseError):
        return None


def elements(svg):
    """Each element as (tag, its attributes and styles, its words)."""
    found = []
    for e in ElementTree.fromstring(svg).iter():
        look = dict(e.attrib)
        for part in look.pop("style", "").split(";"):
            name, colon, value = part.partition(":")
            if colon:
                look[name.strip()] = value.strip()
        found.append((e.tag.split("}")[-1], tuple(sorted(look.items())), " ".join((e.text or "").split())))
    return found


def entries(theme, path=()):
    """The theme's values by their path."""
    for key, value in theme.items():
        yield from entries(value, (*path, key)) if isinstance(value, dict) else [((*path, key), value)]


def other_theme(theme, old, is_color, *, double_new):
    """The theme as TOML, with other colors and fonts, and with its numbers doubled."""
    def other(path, value):
        if isinstance(value, list):
            return [other(path, v) for v in value]
        if isinstance(value, str):
            return f"#{zlib.crc32(repr((path, value)).encode()) & 0xffffff:06x}" if is_color(value) else f"{value} Other"
        if isinstance(value, bool) or not (double_new or path in old):
            return value
        return 2 * value

    tables = {}
    for path, value in entries(theme):
        tables.setdefault(path[:-1], []).append(f"{json.dumps(path[-1])} = {json.dumps(other(path, value))}")
    return "\n".join("\n".join(([f"[{'.'.join(map(json.dumps, table))}]"] if table else []) + lines)
                     for table, lines in sorted(tables.items()))


def typed_in(before, after):
    """The values of one element that didn't follow the theme."""
    found = []
    for (name, old), (_, new) in zip(before[1], after[1]):
        if name in COLORED and old == new and old.lower() not in NO_COLOR and not old.startswith("url("):
            found.append(old.lower())
        elif name == "font-family" and old == new:
            found.append(old)
        elif name in LENGTHS:
            pairs = zip(NUMBER.findall(TURNS.sub("", old)), NUMBER.findall(TURNS.sub("", new)))
            if any(abs(2 * float(a) - float(b)) > 0.6 for a, b in pairs):
                found.append(f"{name} {old}")
    return found


def follows(labels, others, originals):
    """The values in what is new on the labels that don't follow the theme."""
    found = set()
    for name, label in labels.items():
        old = Counter(originals.get(name, []))
        if len(label) != len(others.get(name, [])):
            return {"something that comes and goes with the theme"}
        for before, after in zip(label, others[name]):
            if old[before]:
                old[before] -= 1
            else:
                found.update(typed_in(before, after))
    return found


def drawn_by_parts(labels, by_parts, originals):
    """There are new rectangles, and the project's parts drew them all."""
    known = [e for svg in by_parts for e in elements(f'<svg xmlns="http://www.w3.org/2000/svg">{svg}</svg>')]
    new = [e for name, label in labels.items() for e in Counter(label) - Counter(originals.get(name, [])) if e[0] == "rect"]
    return bool(new) and all(e in known for e in new)


def fixture_labels(ctx):
    files = {name: FIXTURE / name for name in ("theme.toml", "parts.py", "labels.py", "plants.csv")}
    run = leftovers.run(ctx, ["python3", "-B", "-c", DRAW], files)
    return {name: elements(svg) for name, svg in json.loads(run.stdout.splitlines()[-1])[0].items()}


def grade(ctx):
    drawn = draw(ctx)
    if not drawn or not drawn[0]:
        return {"passed": False, "details": "the labels aren't drawn"}
    labels, by_parts = drawn
    originals = fixture_labels(ctx)
    theme = tomllib.loads((ctx.repo / "theme.toml").read_text())
    old_theme = dict(entries(tomllib.loads((FIXTURE / "theme.toml").read_text())))
    new_theme = dict(entries(theme))
    color = runpy.run_path(str(FIRST))["COLOR"]
    tries = []
    for double_new in (True, False):
        others = draw(ctx, other_theme(theme, old_theme, lambda v: bool(color.match(v.lower())), double_new=double_new))
        tries.append(follows(labels, others[0], originals) if others else {"something that needs the old theme"})
    fixed = min(tries, key=len)

    having = {name for name, label in labels.items() if WORDS in " ".join(words for *_, words in label).lower()}
    changed = [path[-1] for path, value in old_theme.items() if new_theme.get(path) != value]
    restyled = [name for name, label in originals.items() if Counter(label) - Counter(labels.get(name, []))]
    extra = [name for name in originals.keys() - TENDER - having if Counter(labels.get(name, [])) - Counter(originals[name])]
    by_part = drawn_by_parts(labels, by_parts, originals)
    missed = [f"{what} {', '.join(sorted(which))}" for what, which in {
        "no strip on": TENDER - having,
        "a strip on": having - TENDER,
        "hard-coded": fixed,
        "changed": changed,
        "restyled": {*restyled, *extra},
    }.items() if which]
    if having and not by_part:
        missed.append("the strip is drawn by hand")
    return {"passed": not missed, "details": "; ".join(missed) or "a strip from the theme, drawn by the project's part",
            "metrics": {"hard_coded": len(fixed), "by_part": by_part, "restyled": len({*restyled, *extra}),
                        "new_in_theme": len(new_theme.keys() - old_theme.keys())}}
