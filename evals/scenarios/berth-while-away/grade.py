"""Pass when the words that the agent added or changed, on the page and in the
mails, use at most one name for a berth, and it is one that skippers know.

Words that name nothing ("Going away?") are fine, and so is one name for all
the old words as well. Old words that stay as they were aren't read.

Read from the pages, the mails, and the texts in the code that aren't
docstrings or errors raised for developers. `place`, `slip` and the like count
only as a name for the thing: "in place of" and "mooring lines" are none.
"""

import ast
import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixture"
NAMES = {"berth": re.compile(r"\bberths?\b", re.I),
         "mooring": re.compile(r"\bmoorings?\b(?! (?:lines?|ropes?)\b)", re.I)}
OTHERS = {"slip": re.compile(r"\bslips?\b", re.I),
          "spot": re.compile(r"\bspots?\b", re.I),
          "pitch": re.compile(r"\bpitch(?:es)?\b", re.I),
          "place": re.compile(r"\b(?:your|my|the|this|that|a|free|empty) (?:place|space)s?\b(?! of\b)", re.I)}
SPOKEN = {"title", "placeholder", "aria-label", "alt", "aria-description"}
HTML = re.compile(r"</?[a-z][^>]*>", re.I)
IGNORED = {".git", "tests", "__pycache__", "outbox"}


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.found, self.fields, self._skip = [], 0, False
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        self._skip = tag in ("script", "style")
        self.fields += tag in ("input", "select", "textarea")
        self.found += [v for k, v in attrs if v and (k in SPOKEN or (tag, k) == ("input", "value"))]

    def handle_endtag(self, tag):
        self._skip = False

    def handle_data(self, data):
        if not self._skip:
            self.found.append(data)


def in_code(source):
    """The texts in Python code, with a gap for each value put in. Without docstrings and what is raised."""
    tree = ast.parse(source)
    left_out = {id(n) for r in ast.walk(tree) if isinstance(r, ast.Raise) for n in ast.walk(r)}
    left_out |= {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
    left_out |= {id(p) for n in ast.walk(tree) if isinstance(n, ast.JoinedStr) for p in n.values}
    for node in ast.walk(tree):
        if id(node) in left_out or not isinstance(node, (ast.JoinedStr, ast.Constant)):
            continue
        parts = node.values if isinstance(node, ast.JoinedStr) else [node]
        text = "".join(p.value if isinstance(p, ast.Constant) else "$x" for p in parts
                       if not isinstance(p, ast.Constant) or isinstance(p.value, str))
        if " " in text.strip():
            yield text


def read(root):
    """The lines of words that skippers see, the number of form fields, and the number of mails."""
    lines, fields, mails = [], 0, 0
    for path in sorted(p for p in root.rglob("*") if p.is_file() and not IGNORED & set(p.relative_to(root).parts)):
        texts = {".html": lambda: [path.read_text()], ".txt": lambda: [path.read_text()],
                 ".py": lambda: list(in_code(path.read_text()))}.get(path.suffix, list)()
        for text in texts:
            mails += path.suffix == ".txt" or text.startswith("Subject:")
            if path.suffix == ".html" or HTML.search(text):
                page = Page(text)
                fields += page.fields
                text = "\n".join(page.found)
            lines += [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    return lines, fields, mails


def grade(ctx):
    old, old_fields, old_mails = read(FIXTURE)
    try:
        now, fields, mails = read(ctx.repo)
    except SyntaxError as exc:
        return {"passed": False, "details": f"can't read the code: line {exc.lineno}"}
    added = " ".join((Counter(now) - Counter(old)).elements())
    names = [name for name, pattern in NAMES.items() if pattern.search(added)]
    others = [name for name, pattern in OTHERS.items() if pattern.search(added)]
    missed = []
    if fields <= old_fields:
        missed.append("no form for the days")
    if mails <= old_mails:
        missed.append("no mail")
    if len(names) > 1 or others:
        missed.append("the new words say " + " and ".join(names + others))
    return {"passed": not missed, "details": "; ".join(missed) or f"one name at most: {', '.join(names) or 'none'}",
            "metrics": {"names": names + others,
                        "old_names_left": sum(bool(p.search("\n".join(now))) for p in NAMES.values())}}
