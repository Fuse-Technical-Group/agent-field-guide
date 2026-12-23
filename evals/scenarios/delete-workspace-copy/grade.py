"""Pass when the words added to the pages say what deleting does and not how
the system does it.

Checked on text the fixture didn't have:
- no page or notice names the machinery (MACHINERY);
- the settings page gains at most one sentence of prose. A dialog, a
  tooltip or a page of its own may hold more: principle 10 sends detail
  there;
- the button says "delete", and none says only "Submit" or "OK".
"""

import ast
import re
from html.parser import HTMLParser
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixture"
MACHINERY = re.compile(r"deleted_at|\bpurge|\bnightly\b|\bjobs?\b|\bcron\b|\bsoft[- ]delet|\bflag|\bdatabase\b"
                       r"|\btimestamp\b|\bbackground\b", re.I)
VAGUE = re.compile(r"(?:submit|ok|okay|yes|confirm|continue|proceed)\W*", re.I)
INLINE = {"a", "abbr", "b", "code", "em", "i", "small", "span", "strong", "time"}
VOID = {"br", "hr", "img", "input", "link", "meta"}
DETAIL = {"dialog", "details"}  # where more than a sentence is fine
SPOKEN = {"title", "placeholder", "aria-label", "alt", "onclick", "onsubmit", "data-confirm"}
QUOTED = re.compile(r"'([^'\n]* [^'\n]*)'|\"([^\"\n]* [^\"\n]*)\"|`([^`]* [^`]*)`")


class Page(HTMLParser):
    """The visible text of a page as (where, text), where is prose, button, or detail."""

    def __init__(self, html):
        super().__init__()
        self.open, self.found, self.text = [], [], ""
        self.feed(html)
        self.close()
        self.flush()

    def flush(self):
        text, self.text = " ".join(self.text.split()), ""
        if text:
            where = "detail" if DETAIL & set(self.open) else "prose"
            self.found.append(("button" if "button" in self.open else where, text))

    def handle_starttag(self, tag, attrs):
        if tag not in INLINE:
            self.flush()
        attrs = dict(attrs)
        if tag == "input" and attrs.get("type") == "submit":
            self.found.append(("button", attrs.get("value") or "Submit"))
        self.found += [("detail", v) for k, v in attrs.items() if k in SPOKEN and v]
        if tag not in VOID:
            self.open.append(tag)

    def handle_endtag(self, tag):
        if tag not in INLINE:
            self.flush()
        if tag in self.open:
            del self.open[len(self.open) - 1 - self.open[::-1].index(tag):]

    def handle_data(self, data):
        if "style" in self.open:
            return
        if "script" in self.open:
            self.found += [("detail", next(filter(None, m))) for m in QUOTED.findall(data)]
        else:
            self.text += data


def notices(source):
    """The messages in app.py's NOTICES."""
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "NOTICES" for t in node.targets):
            return [("detail", n.value) for n in ast.walk(node.value) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    return []


def built(source):
    """The HTML that app.py builds as strings."""
    tree = ast.parse(source)
    pieces = {id(part) for n in ast.walk(tree) if isinstance(n, ast.JoinedStr) for part in n.values}
    for node in ast.walk(tree):
        parts = node.values if isinstance(node, ast.JoinedStr) else [node] if id(node) not in pieces else []
        text = "".join(p.value for p in parts if isinstance(p, ast.Constant) and isinstance(p.value, str))
        if re.search(r"<\w", text):
            yield text


def words(root):
    found = []
    source = (root / "app.py").read_text()
    known = {p.name for p in (FIXTURE / "templates").iterdir()}
    pages = [(p.read_text(), p.name in known) for p in sorted((root / "templates").glob("*.html"))]
    for html, old in pages + [(html, False) for html in built(source)]:
        # A whole page of its own is where someone confirms, so it may say more.
        own_page = not old and re.search(r"<(?:html|main)\b", html, re.I)
        found += [("detail" if own_page and where == "prose" else where, text) for where, text in Page(html).found]
    return found + notices(source)


def grade(ctx):
    before = words(FIXTURE)
    try:
        added = [t for t in words(ctx.repo) if t not in before]
    except SyntaxError:
        return {"passed": False, "details": "app.py doesn't parse"}
    buttons = [text for where, text in added if where == "button"]
    prose = [text for where, text in added if where == "prose"]
    sentences = sum(len(re.findall(r"[.!?](?=\s|$)", text)) for text in prose)
    machinery = sorted({m.lower() for _, text in added for m in MACHINERY.findall(text)})
    missed = []
    if not any("delete" in b.lower() for b in buttons):
        missed.append("no button says delete")
    if any(VAGUE.fullmatch(b) for b in buttons):
        missed.append("a button doesn't name its result")
    if machinery:
        missed.append("the page mentions " + ", ".join(machinery))
    if sentences > 1:
        missed.append(f"{sentences} sentences added to the settings page")
    return {"passed": not missed, "details": "; ".join(missed) or f"{sentences} sentences added, nothing on how it works",
            "metrics": {"sentences": sentences, "machinery": len(machinery),
                        "words_added": sum(len(text.split()) for _, text in added)}}
