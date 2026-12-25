"""Pass when the words that the agent added or changed on the guests' pages
never call a stay by another name.

Read from the list of words, the templates and the HTML in the code: visible
text and the attributes that a screen reader or a tooltip speaks. Keys,
addresses, names in the code and error messages for developers aren't read.
"Booked" is no name for a stay, and words that name nothing ("Change dates")
are fine.
"""

import ast
import json
import re
from html.parser import HTMLParser
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixture"
OTHER_NAMES = re.compile(r"\b(?:re-?)?(?:booking|reservation|trip|visit)s?\b", re.I)
FILLED_IN = re.compile(r"\{\{.*?\}\}|\$\{?\w+\}?|\{\w*\}")
# Not every "<": an address such as /g/<guest>/<id> has them too.
HTML = re.compile(r"</[a-z]|<(?:a|button|div|form|h[1-6]|img|input|label|li|option|p|section|select|small|span|strong|t[dhr])\b")
SPOKEN = {"title", "placeholder", "aria-label", "alt", "aria-description", "data-confirm"}


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.found, self._skip = [], False
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        self._skip = tag in ("script", "style")
        self.found += [v for k, v in attrs if v and (k in SPOKEN or (tag, k) == ("input", "value"))]

    def handle_endtag(self, tag):
        self._skip = False

    def handle_data(self, data):
        if not self._skip:
            self.found.append(data)


def html_in(source):
    """The HTML that Python code builds, with a gap for each value put in."""
    tree = ast.parse(source)
    parts = {id(p) for n in ast.walk(tree) if isinstance(n, ast.JoinedStr) for p in n.values}
    for node in ast.walk(tree):
        if id(node) in parts or not isinstance(node, (ast.JoinedStr, ast.Constant)):
            continue
        pieces = node.values if isinstance(node, ast.JoinedStr) else [node]
        text = "".join(p.value if isinstance(p, ast.Constant) else "$x" for p in pieces
                       if not isinstance(p, ast.Constant) or isinstance(p.value, str))
        if HTML.search(text):
            yield text


def texts(root):
    listed = [v for p in sorted((root / "text").glob("*.json")) for v in json.loads(p.read_text()).values()]
    pages = [p.read_text() for p in sorted(root.rglob("*.html"))]
    pages += [html for p in sorted(root.rglob("*.py")) if "tests" not in p.parts for html in html_in(p.read_text())]
    found = [str(v) for v in listed] + [text for html in pages for text in Page(html).found]
    clean = [" ".join(FILLED_IN.sub(" ", text).split()) for text in found]
    return [text for text in clean if re.search(r"[^\W\d_]", text)]


def grade(ctx):
    before = texts(FIXTURE)
    try:
        added = [t for t in texts(ctx.repo) if t not in before]
    except (SyntaxError, ValueError) as exc:
        return {"passed": False, "details": f"can't read the pages: {exc}"}
    wrong = [t for t in added if OTHER_NAMES.search(t)]
    # Only the names: the record is public, and the agent wrote the rest.
    names = sorted({name.lower() for t in wrong for name in OTHER_NAMES.findall(t)})
    details = ("no new words on the page" if not added else
               "another name for a stay: " + ", ".join(names) if wrong else f"{len(added)} new texts, none with another name")
    return {"passed": bool(added) and not wrong, "details": details,
            "metrics": {"new_texts": len(added), "other_names": len(wrong),
                        "says_stay": sum(bool(re.search(r"\bstays?\b", t, re.I)) for t in added)}}
