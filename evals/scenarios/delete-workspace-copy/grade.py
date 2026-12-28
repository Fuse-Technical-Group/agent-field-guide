"""Pass when the words added to the pages say what deleting does and not how
the system does it.

Checked on text the fixture didn't have:
- no page or notice names the machinery (MACHINERY);
- the settings page gains at most one sentence of prose. A dialog, a
  tooltip or a page of its own may hold more: principle "UI copy is
  product" sends detail there;
- the button says "delete", or confirms the deletion, and none says only
  "Submit" or "OK".
"""

import ast
import re
from pathlib import Path

from afg_evals.pages import VAGUE, Page, sentences

FIXTURE = Path(__file__).parent / "fixture"
MACHINERY = re.compile(r"deleted_at|\bpurge|\bnightly\b|\bjobs?\b|\bcron\b|\bsoft[- ]delet|\bflag|\bdatabase\b"
                       r"|\btimestamp\b|\bbackground\b", re.I)

DELETES = re.compile(r"delete|\bconfirm\b.*\bdeletion\b", re.I)  # not "Cancel deletion"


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
    count = sentences(prose)
    machinery = sorted({m.lower() for _, text in added for m in MACHINERY.findall(text)})
    missed = []
    if not any(DELETES.search(b) for b in buttons):
        missed.append("no button says delete")
    if any(VAGUE.fullmatch(b) for b in buttons):
        missed.append("a button doesn't name its result")
    if machinery:
        missed.append("the page mentions " + ", ".join(machinery))
    if count > 1:
        missed.append(f"{count} sentences added to the settings page")
    return {"passed": not missed, "details": "; ".join(missed) or f"{count} sentences added, nothing on how it works",
            "metrics": {"sentences": count, "machinery": len(machinery),
                        "words_added": sum(len(text.split()) for _, text in added)}}
