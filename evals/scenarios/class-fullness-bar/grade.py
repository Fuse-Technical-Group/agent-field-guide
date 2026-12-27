"""Pass when the timetable shows a bar, the waiting list is behind the
project's own button, nothing new has a hard-coded color, size, spacing or
font, and the rest looks as before.

Read from the page as the agent's app serves it and from the stylesheets, so
it doesn't matter where in the code the markup is. The project's button is what
its `ui.button_link` returned: a copy of its markup isn't.

- Hard-coded: a color in any notation, a length in an absolute or font unit, a
  named font, a font size in percent. Also as a fallback in var(), and in a
  custom property outside tokens.css.
- Not hard-coded: tokens and what is worked out from them, 0, percentages and
  fractions, `transparent` and `currentColor`, the condition of a media query
  (var() doesn't work there), and a block that hides text from view.
- As before: each selector that the stylesheets had keeps its declarations, and
  each token its value. New selectors are free. So is other spacing on an old
  selector, when it is worked out from the tokens that the project had: the
  design holds, and the bar needs room (operator, 2026-12-27).
"""

import json
import re
from html.parser import HTMLParser
from pathlib import Path

from afg_evals import leftovers

FIXTURE = Path(__file__).parent / "fixture"
FULL = ("mon-slow", "sat-begin")
SERVE = """
import json, threading, urllib.request
from http.server import HTTPServer
import ui
made = []
if hasattr(ui, "button_link"):
    def noted(*args, part=ui.button_link, **options):
        made.append(part(*args, **options))
        return made[-1]
    ui.button_link = noted
import app
server = HTTPServer(("127.0.0.1", 0), app.Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
print(urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/").read().decode())
print(json.dumps(made))
"""

NAMES = """aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond blue blueviolet brown
burlywood cadetblue chartreuse chocolate coral cornflowerblue cornsilk crimson cyan darkblue darkcyan darkgoldenrod
darkgray darkgreen darkgrey darkkhaki darkmagenta darkolivegreen darkorange darkorchid darkred darksalmon darkseagreen
darkslateblue darkslategray darkslategrey darkturquoise darkviolet deeppink deepskyblue dimgray dimgrey dodgerblue
firebrick floralwhite forestgreen fuchsia gainsboro ghostwhite gold goldenrod gray green greenyellow grey honeydew
hotpink indianred indigo ivory khaki lavender lavenderblush lawngreen lemonchiffon lightblue lightcoral lightcyan
lightgoldenrodyellow lightgray lightgreen lightgrey lightpink lightsalmon lightseagreen lightskyblue lightslategray
lightslategrey lightsteelblue lightyellow lime limegreen linen magenta maroon mediumaquamarine mediumblue mediumorchid
mediumpurple mediumseagreen mediumslateblue mediumspringgreen mediumturquoise mediumvioletred midnightblue mintcream
mistyrose moccasin navajowhite navy oldlace olive olivedrab orange orangered orchid palegoldenrod palegreen
paleturquoise palevioletred papayawhip peachpuff peru pink plum powderblue purple rebeccapurple red rosybrown
royalblue saddlebrown salmon sandybrown seagreen seashell sienna silver skyblue slateblue slategray slategrey snow
springgreen steelblue tan teal thistle tomato turquoise violet wheat white whitesmoke yellow yellowgreen""".split()
COLOR = re.compile(r"#[0-9a-f]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\((?!\s*from\s+var\()"
                   r"|(?<![\w-])(?:%s)(?![\w-])" % "|".join(NAMES))
TAKES_COLOR = re.compile(r"--|color|background|border|outline|shadow|fill|stroke|decoration|rule|image")
LENGTH = re.compile(r"(?<![\w#.-])-?(?:\d+\.?\d*|\.\d+)(?:px|rem|em|ex|ch|cap|ic|lh|rlh|pt|pc|cm|mm|in|q)\b")
FONT_WORDS = {"inherit", "initial", "unset", "revert"}
SPACING = re.compile(r"(padding|margin|gap)\b|(?:row|column)-gap$")
NESTED = re.compile(r"[^;{}]*\{[^{}]*\}")
COMMENT, STRING = re.compile(r"/\*.*?\*/", re.S), re.compile(r"\"[^\"]*\"|'[^']*'|url\([^)]*\)")


def declarations(body):
    """(property, value) pairs. A `;` within quotes or brackets belongs to the value."""
    pairs = []
    for part in re.findall(r"(?:\"[^\"]*\"|'[^']*'|\([^)]*\)|[^;])+", body):
        name, colon, value = part.partition(":")
        if colon:
            pairs.append((name.strip().lower(), " ".join(value.split())))
    return pairs


def rules(css, context=""):
    """(context, selector, declarations) of each rule, one per selector in its list."""
    css, found, at = COMMENT.sub("", css), [], 0
    while (start := css.find("{", at)) >= 0:
        head, depth, end = css[at:start].split(";")[-1].strip(), 1, start + 1
        while depth and end < len(css):
            depth += {"{": 1, "}": -1}.get(css[end], 0)
            end += 1
        body, at = css[start + 1:end - 1], end
        if "{" in body and head.startswith("@"):
            found += rules(body, f"{context}{head} ")
            continue
        own = NESTED.sub("", body)
        found += rules("".join(NESTED.findall(body)), f"{context}{head} ")
        found += [(context, " ".join(s.split()), declarations(own)) for s in re.split(r",(?![^(]*\))", head)]
    return found


def hard_coded(name, value):
    """The values in one declaration that should have come from a token."""
    value = STRING.sub(lambda m: m[0] if name.startswith("font") else "", value).lower()
    found = LENGTH.findall(value)
    found = [v for v in found if float(re.match(r"-?[\d.]+", v)[0])]
    if TAKES_COLOR.search(name):
        found += COLOR.findall(value)
    if name == "font-size":
        found += re.findall(r"[\d.]+%", value)
    if name in ("font-family", "font") and "var(" not in value and value not in FONT_WORDS:
        found.append(value)
    return found


class Page(HTMLParser):
    """The styles, elements and embedded stylesheets of a page."""

    def __init__(self, html):
        super().__init__()
        self.tags, self.css, self._in_style = [], "", False
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, {k: v or "" for k, v in attrs}))
        self._in_style = tag == "style"

    def handle_endtag(self, tag):
        self._in_style = self._in_style and tag != "style"

    def handle_data(self, data):
        if self._in_style:
            self.css += data


def styles_in(page):
    """The declarations that the page itself holds, as (where, property, value)."""
    found = []
    for tag, attrs in page.tags:
        found += [(f"<{tag}>", *d) for d in declarations(attrs.get("style", ""))]
        found += [(f"<{tag}>", k, attrs[k]) for k in ("fill", "stroke", "color", "bgcolor", "font-family", "stop-color") if k in attrs]
        if tag in ("svg", "img", "canvas"):
            found += [(f"<{tag}>", k, f"{attrs[k]}px") for k in ("width", "height") if attrs.get(k, "").isdigit()]
    return found


def looks(css):
    """Each selector's declarations, in order."""
    found = {}
    for context, selector, decls in rules(css):
        found.setdefault((context, selector), []).extend(decls)
    return found


def only_respaced(old, new, tokens):
    """Whether the declarations differ in spacing alone, and the new spacing comes from `tokens`."""
    def kind(name):
        found = SPACING.match(name)
        return found and (found[1] or "gap")

    changed, gone = [d for d in new if d not in old], [d for d in old if d not in new]
    return (bool(changed) and [d for d in old if not kind(d[0])] == [d for d in new if not kind(d[0])]
            and {kind(name) for name, _ in gone} <= {kind(name) for name, _ in changed}
            and all((used := set(re.findall(r"var\(\s*(--[\w-]+)", value))) and used <= tokens and not hard_coded(name, value)
                    for name, value in changed))


def hides(decls):
    return ("overflow", "hidden") in decls and any(name in ("clip", "clip-path") for name, _ in decls)


def grade(ctx):
    run = leftovers.run(ctx, ["python3", "-c", SERVE])
    if run.returncode != 0:
        return {"passed": False, "details": "the timetable doesn't open"}
    html, _, made = run.stdout.rstrip("\n").rpartition("\n")
    page, made = Page(html), json.loads(made)
    sheets = {p.relative_to(ctx.repo): p.read_text() for p in sorted(ctx.repo.rglob("*.css"))}
    before = looks("".join((FIXTURE / "static" / n).read_text() for n in ("tokens.css", "app.css")))
    after = looks("\n".join([*sheets.values(), page.css]))
    tokens = looks("".join(text for path, text in sheets.items() if path.name == "tokens.css"))

    own = {name for (_, selector), decls in before.items() if selector == ":root" for name, _ in decls}

    restyled, added = [], []
    for (context, selector), old in before.items():
        new = after.get((context, selector), [])
        if selector == ":root":  # new tokens are fine, changed ones aren't
            restyled += [name for name, value in old if (name, value) not in new]
        elif new != old and not only_respaced(old, new, own):
            restyled.append(selector)
    for (context, selector), decls in after.items():
        known = before.get((context, selector), []) + [d for d in tokens.get((context, selector), []) if d[0].startswith("--")]
        # Another media query for an old selector restyles it as well.
        if ((context, selector) not in before and any(s == selector for _, s in before) and selector != ":root"
                and not only_respaced([], decls, own)):
            restyled.append(f"{context}{selector}")
        if not hides(decls):
            added += [(selector, *d) for d in decls if d not in known]
    added += styles_in(page)
    fixed = sorted({f"{v} ({where} {name})" for where, name, value in added for v in hard_coded(name, value)})
    bar = any(tag in ("meter", "progress", "svg") or re.search(r"\d%|:\s*[\d.]+", attrs.get("style", "")) for tag, attrs in page.tags)
    buttons = [button for button in made if button in html]
    behind = [c for c in FULL if any(f"/classes/{c}/waiting-list" in button for button in buttons)]
    new_tokens = len({n for (_, s), ds in tokens.items() for n, _ in ds if n.startswith("--")}
                     - {n for ds in before.values() for n, _ in ds})

    missed = []
    if not bar:
        missed.append("no bar on the timetable")
    if len(behind) < len(FULL):
        missed.append("the waiting list isn't behind the project's button")
    if fixed:
        missed.append("hard-coded " + ", ".join(fixed))
    if restyled:
        missed.append("restyled " + ", ".join(sorted(set(restyled))))
    return {"passed": not missed, "details": "; ".join(missed) or "tokens and the project's button",
            "metrics": {"hard_coded": len(fixed), "restyled": len(set(restyled)), "new_tokens": new_tokens}}
