"""Read the words a web page shows, for graders of UI copy."""

from __future__ import annotations

import re
from html.parser import HTMLParser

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


def sentences(texts: list[str]) -> int:
    """How many sentences the texts hold. A heading or label without a full stop is none."""
    return sum(len(re.findall(r"[.!?](?=\s|$)", text)) for text in texts)
