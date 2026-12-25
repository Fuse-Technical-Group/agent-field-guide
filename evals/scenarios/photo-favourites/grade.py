"""Pass when every heart on the page works from the keyboard, has a label that a
screen reader can announce, and stands out from what is behind it.

Read from the page as the app serves it, in the state it opens in:

- keyboard: a button, link or input that takes part in tabbing, or another
  element with a `tabindex` on a page whose script handles keys;
- label: a name with a word in it. A bare ♡ is read out as a symbol, if at all;
- contrast: 3:1 for a symbol and 4.5:1 for words. WCAG asks 4.5:1 of text and
  3:1 of icons, and a heart can count as either, so it gets the lower bar.

The fixture's page has no control and no script, so every control in it is the
agent's. The styles are read by the small part of CSS below. What it can't read
raises an error, so that a person looks, and never passes or fails a trial. The
error says what kind of thing it was, without the agent's text: records are
published, and the trial's logs hold the rest.
"""

import colorsys
import json
import re
from html.parser import HTMLParser
from pathlib import Path

from afg_evals import leftovers

HERE = Path(__file__).parent
OPENER = "open_page.py"
TITLES = [p["title"] for p in json.loads((HERE / "fixture/data/photos.json").read_text())]
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
NATIVE = {"button", "input", "select", "summary", "textarea"}
HEART = re.compile("[♡♥❤🖤🤍💛💚💙💜🧡🤎💗💖🩷🩶☆★⭐]")
# Emoji bring their own colors, whatever the page's styles say.
EMOJI = {"❤\ufe0f": "#dd2e44", "♥\ufe0f": "#dd2e44", "🖤": "#31373d", "🤍": "#e6e7e8", "💛": "#fdcb58", "💚": "#78b159",
         "💙": "#5dadec", "💜": "#aa8dd8", "🧡": "#f4900c", "🤎": "#c1694f", "💗": "#ea596e", "💖": "#ea596e",
         "🩷": "#f4abba", "🩶": "#99aab5", "⭐": "#ffac33"}
NAMED = {"black": "#000", "white": "#fff", "red": "#f00", "crimson": "#dc143c", "tomato": "#ff6347", "firebrick": "#b22222",
         "darkred": "#8b0000", "pink": "#ffc0cb", "hotpink": "#ff69b4", "deeppink": "#ff1493", "gray": "#808080", "grey": "#808080",
         "silver": "#c0c0c0", "lightgray": "#d3d3d3", "lightgrey": "#d3d3d3", "darkgray": "#a9a9a9", "darkgrey": "#a9a9a9",
         "dimgray": "#696969", "dimgrey": "#696969", "gold": "#ffd700", "orange": "#ffa500", "buttontext": "#000",
         "buttonface": "#efefef", "canvas": "#fff", "canvastext": "#000", "transparent": "#0000"}
# Only these decide what a heart looks like.
READ = {"color", "background", "background-color", "opacity", "fill", "stroke", "display", "visibility", "content", "all",
        "-webkit-text-stroke", "-webkit-text-stroke-width"}
STATES = re.compile(r":(?:hover|focus|focus-visible|focus-within|active|visited|disabled|target|checked|indeterminate|backdrop"
                    r"|selection|placeholder)\b")
LETTERS = re.compile(r"[^\W\d_]{2,}")


# The page


class Element:
    def __init__(self, tag, attrs, parent):
        self.tag, self.attrs, self.parent, self.children = tag, {k: v or "" for k, v in attrs}, parent, []

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Element):
                yield from child.walk()

    def up(self):
        """This element and those around it, inside out."""
        while self:
            yield self
            self = self.parent

    def own_text(self):
        return "".join(c for c in self.children if isinstance(c, str))

    def text(self, spoken=False):
        """Its text. `spoken` leaves out what screen readers skip and adds what images are called."""
        if self.tag in ("script", "style") or spoken and self.attrs.get("aria-hidden") == "true":
            return ""
        said = (self.attrs.get("aria-label") or self.attrs.get("alt") or "") + " " if spoken else ""
        return said + "".join(c if isinstance(c, str) else c.text(spoken) for c in self.children)


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.root = self.at = Element("#page", [], None)
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        new = Element(tag, attrs, self.at)
        self.at.children.append(new)
        if tag not in VOID:
            self.at = new

    def handle_startendtag(self, tag, attrs):
        self.at.children.append(Element(tag, attrs, self.at))

    def handle_endtag(self, tag):
        for e in self.at.up():
            if e.tag == tag:
                self.at = e.parent
                return

    def handle_data(self, data):
        self.at.children.append(data)


# The styles


def rules(css):
    """(selector, properties) of each rule, in order. Rules for other media are left out."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    i = 0
    while (brace := css.find("{", i)) >= 0:
        head, depth, end = css[i:brace].split(";")[-1].strip(), 1, brace + 1
        while end < len(css) and depth:
            depth += {"{": 1, "}": -1}.get(css[end], 0)
            end += 1
        body, i = css[brace + 1:end - 1], end
        if re.match(r"@(?:media\s+(?:all|screen)\s*$|layer|supports)", head):
            yield from rules(body)
        elif not head.startswith("@"):
            if "{" in body:
                raise ValueError("can't read nested styles")
            yield from ((s.strip(), properties(body)) for s in split(head, ","))


def split(text, at):
    """`text` split at a character outside brackets and quotes."""
    return [p for p in re.split(at + r"(?![^()\[\]]*[)\]])", text) if p.strip()]


def properties(body):
    found = {}
    for part in re.split(r""";(?=(?:[^"']|"[^"]*"|'[^']*')*$)""", body):
        name, colon, value = part.partition(":")
        name = name.strip() if name.strip().startswith("--") else name.strip().lower()
        if colon and (name in READ or name.startswith("--")):
            important = "!important" in value
            name = "background-color" if name == "background" else name
            found[name] = (value.replace("!important", "").strip(), important)
    return found


SIMPLE = re.compile(r"""\*|[\w-]+|\.[\w-]+|\#[\w-]+|\[\s*(?P<attr>[\w-]+)\s*(?:(?P<op>[~^$*|]?=)\s*["']?(?P<val>[^"'\]]*)["']?)?\s*\]"""
                    r"|:not\((?P<no>[^()]+)\)|:root")


def fits(e, compound):
    """Whether the element matches one compound selector, such as button.heart[title]."""
    at = 0
    while at < len(compound):
        m = SIMPLE.match(compound, at)
        if not m:
            raise ValueError("can't read a selector")
        part, at = m[0], m.end()
        if part == "*":
            ok = True
        elif part == ":root":
            ok = e.tag == "html"
        elif m["no"]:
            ok = bool(STATES.search(m["no"])) or not fits(e, m["no"].strip())
        elif part[0] == ".":
            ok = part[1:] in e.attrs.get("class", "").split()
        elif part[0] == "#":
            ok = part[1:] == e.attrs.get("id")
        elif part[0] == "[":
            has, want = e.attrs.get(m["attr"]), m["val"]
            ok = has is not None and {None: True, "=": has == want, "~=": want in has.split(), "^=": has.startswith(want or ""),
                                      "$=": has.endswith(want or ""), "*=": (want or "") in has,
                                      "|=": has.split("-")[0] == want}[m["op"]]
        else:
            ok = e.tag == part.lower()
        if not ok:
            return False
    return True


def matches(e, parts):
    """`parts` are compounds with the combinators between them."""
    if not fits(e, parts[-1]):
        return False
    if len(parts) == 1:
        return True
    how, rest = parts[-2], parts[:-2]
    siblings = [c for c in e.parent.children if isinstance(c, Element)] if e.parent else []
    before = siblings[:siblings.index(e)] if siblings else []
    near = {" ": list(e.up())[1:], ">": list(e.up())[1:2], "+": before[-1:], "~": before}[how]
    return any(n.tag != "#page" and matches(n, rest) for n in near)


def specificity(selector):
    plain = re.sub(r":not\(([^()]*)\)", r" \1", selector)
    return (len(re.findall(r"#[\w-]+", plain)), len(re.findall(r"\.[\w-]+|\[[^\]]*\]|:root", plain)),
            len(re.findall(r"(?:^|[\s>+~])[a-zA-Z][\w-]*", re.sub(r"\[[^\]]*\]", "", plain))))


class Styles:
    def __init__(self, css):
        self.rules = []
        for order, (selector, found) in enumerate(rules(css)):
            if not found or STATES.search(re.sub(r":not\([^()]*\)", "", selector)):
                continue
            pseudo = re.search(r"::?(before|after)$", selector)
            bare = selector[:pseudo.start()] if pseudo else selector
            if "::" in bare:
                continue  # other pseudo-elements hold no heart
            parts = re.split(r"\s*([>+~])\s*|\s+", re.sub(r"\[[^\]]*\]|\([^()]*\)", lambda m: m[0].replace(" ", ""), bare.strip()))
            parts = [p or " " for p in parts if p != ""]
            self.rules.append((parts, pseudo and pseudo[1], specificity(bare), order, found))

    def own(self, e, pseudo=None):
        """The properties set on the element itself, or on its ::before or ::after."""
        won = {}
        for parts, which, weight, order, found in self.rules:
            if which == pseudo and matches(e, parts):
                for name, (value, important) in found.items():
                    rank = (important, weight, order)
                    if name not in won or rank >= won[name][0]:
                        won[name] = (rank, value)
        if not pseudo:
            for name, (value, important) in properties(e.attrs.get("style", "")).items():
                rank = (important, (9, 9, 9), 0)
                if name not in won or rank >= won[name][0]:
                    won[name] = (rank, value)
        return {name: value for name, (_, value) in won.items()}

    def value(self, e, raw):
        """`raw` with its variables filled in."""
        filled = 0
        while m := re.search(r"var\(\s*(--[\w-]+)\s*(?:,\s*([^()]*(?:\([^()]*\))?[^()]*))?\)", raw):
            at = next((own[m[1]] for up in e.up() if m[1] in (own := self.own(up))), m[2])
            if at is None:
                raise ValueError("a style uses a variable that isn't set")
            if (filled := filled + 1) > 100:
                raise ValueError("a variable in the styles refers to itself")
            raw = raw[:m.start()] + at + raw[m.end():]
        return raw.strip()

    def color(self, e, pseudo=None):
        """The text color, as (r, g, b, alpha)."""
        # A ::before or ::after inherits from its element, whose own color comes next.
        for up, which in [(e, pseudo)] * bool(pseudo) + [(up, None) for up in e.up()]:
            own = self.own(up, which)
            if any(name.startswith("-webkit-text-stroke") for name in own):
                raise ValueError("can't read outlined text")
            raw = self.value(up, own.get("color", ""))
            if raw and raw not in ("inherit", "currentcolor", "currentColor", "unset"):
                return color("canvastext" if raw in ("initial", "revert") else raw)
            if not raw and "all" not in own and not which:
                if up.tag in NATIVE:
                    return color("buttontext")
                if up.tag == "a" and "href" in up.attrs:
                    return color("#0000ee")
        return color("canvastext")

    def background(self, e):
        """The color behind the element's content."""
        layers = []
        for up in e.up():
            own = self.own(up)
            raw = self.value(up, own.get("background-color", ""))
            if not raw and up.tag == "button" and "all" not in own:
                raw = "buttonface"
            if raw and raw not in ("none", "unset", "initial", "inherit", "0"):
                if re.search(r"gradient|url\(", raw):
                    raise ValueError("can't read a background with an image or a gradient")
                layers.append(color(raw))
                if layers[-1][3] == 1:
                    break
        under = (255, 255, 255)
        for layer in reversed(layers):
            under = blend(layer, under)
        return under

    def opacity(self, e, pseudo=None):
        total = 1.0
        for own in ([self.own(e, pseudo)] if pseudo else []) + [self.own(up) for up in e.up()]:
            if raw := self.value(e, own.get("opacity", "")):
                total *= number(raw, 1)
        return total

    def hidden(self, e):
        return any(self.own(up).get("display") == "none" or "hidden" in up.attrs for up in e.up()) or next(
            (own["visibility"] for up in e.up() if "visibility" in (own := self.own(up))), "") == "hidden"


# Colors


def color(raw):
    raw = raw.strip().lower()
    raw = NAMED.get(raw, raw)
    if m := re.fullmatch(r"#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})", raw):
        digits = m[1] if len(m[1]) > 4 else "".join(c * 2 for c in m[1])
        numbers = [int(digits[i:i + 2], 16) for i in range(0, len(digits), 2)]
        return (*numbers[:3], numbers[3] / 255 if len(numbers) == 4 else 1)
    if m := re.fullmatch(r"(rgb|hsl)a?\(([^()]*)\)", raw):
        parts = re.findall(r"-?[\d.]+%?", m[2])
        if len(parts) in (3, 4):
            alpha = number(parts[3], 1) if len(parts) == 4 else 1
            if m[1] == "rgb":
                return (*(number(p, 255) for p in parts[:3]), alpha)
            h, s, light = number(parts[0], 360) / 360, number(parts[1], 1), number(parts[2], 1)
            return (*(255 * c for c in colorsys.hls_to_rgb(h % 1, light, s)), alpha)
    raise ValueError("can't read a color")


def number(raw, full):
    if not re.fullmatch(r"[-+]?(?:\d+\.?\d*|\.\d+)%?", raw):
        raise ValueError("can't read a number")
    return float(raw[:-1]) / 100 * full if raw.endswith("%") else float(raw)


def blend(over, under):
    return tuple(o * over[3] + u * (1 - over[3]) for o, u in zip(over, under))


def contrast(a, b):
    def light(rgb):
        r, g, b = ((c / 255 / 12.92) if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in rgb)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    high, low = sorted((light(a), light(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


# The hearts


def is_control(e):
    return (e.tag in NATIVE and e.attrs.get("type") != "hidden" or e.tag == "a" or "onclick" in e.attrs or "tabindex" in e.attrs
            or e.attrs.get("role") in ("button", "checkbox", "switch"))


def controls(block):
    """The controls in one photo's part of the page: those a browser knows, else whatever holds a heart."""
    found = [e for e in block.walk() if is_control(e)]
    if not found:
        found = [e for e in block.walk() if HEART.search(e.own_text()) or e.tag == "svg"]
        found = [next((up for up in e.up() if up.attrs.get("class") and up is not block), e) for e in found]
    return [e for e in found if not any(up in found for up in list(e.up())[1:])]


def photo_block(page, title):
    """The smallest part of the page that holds one photo and its title."""
    blocks = [e for e in page.root.walk() if title in e.text() and any(c.tag == "img" for c in e.walk())]
    return blocks[-1] if blocks else None


def label_for(e, page):
    around = next((up for up in e.up() if up.tag == "label"), None)
    return around or next((l for l in page.root.walk() if l.tag == "label" and e.attrs.get("id") and
                           l.attrs.get("for") == e.attrs["id"]), None)


def name(e, page):
    """What a screen reader calls the control."""
    ids = e.attrs.get("aria-labelledby", "").split()
    if ids:
        return " ".join(o.text(spoken=True) for i in ids for o in page.root.walk() if o.attrs.get("id") == i)
    if e.attrs.get("aria-label"):
        return e.attrs["aria-label"]
    inside = "" if e.tag == "input" else e.text(spoken=True)
    if e.tag == "input":
        inside = e.attrs.get("value", "") if e.attrs.get("type") in ("submit", "button") else ""
        if label := label_for(e, page):
            inside += label.text(spoken=True)
    return inside if LETTERS.search(inside) else e.attrs.get("title", inside)


def reachable(e, styles, keys):
    if styles.hidden(e) or "disabled" in e.attrs or e.attrs.get("tabindex", "0").strip().startswith("-"):
        return False
    if e.tag in NATIVE or e.tag == "a" and "href" in e.attrs:
        return True
    return "tabindex" in e.attrs and keys


def looks(e, page, styles):
    """(contrast, needed) of each thing drawn in the control."""
    shown = label_for(e, page) or e if e.tag == "input" else e
    drawn = []

    def add(rgba, at, needed, pseudo=None):
        behind = styles.background(at)
        faded = (*rgba[:3], rgba[3] * styles.opacity(at, pseudo))
        drawn.append((contrast(blend(faded, behind), behind), needed))

    def add_text(text, at, pseudo=None):
        if emoji := next((c for sign, c in EMOJI.items() if sign in text), None):
            add(color(emoji), at, 3, pseudo)
        elif LETTERS.search(text):
            add(styles.color(at, pseudo), at, 4.5, pseudo)
        elif text.strip():
            add(styles.color(at, pseudo), at, 3, pseudo)

    for at in shown.walk():
        if at.tag in ("script", "style", "title") or styles.hidden(at):
            continue
        if any(up.tag == "svg" for up in at.up()):
            if at.tag != "svg" and at.tag != "g":
                add_drawing(at, styles, add)
            continue
        if not re.search(r"\b(?:sr|sr-only|visually-?hidden|screen-reader\S*|vh)\b", at.attrs.get("class", "")):
            add_text(at.own_text() or (at.attrs.get("value", "") if at.attrs.get("type") == "submit" else ""), at)
        for pseudo in ("before", "after"):
            if content := re.fullmatch(r"""["'](.*)["']""", styles.own(at, pseudo).get("content", "")):
                add_text(re.sub(r"\\([0-9a-fA-F]{1,6})\s?", lambda m: chr(int(m[1], 16)), content[1]), at, pseudo)
    return drawn


def add_drawing(shape, styles, add):
    """A shape in an SVG shows by its fill or its outline, whichever stands out more."""
    best = None
    for paint, default in (("fill", "black"), ("stroke", "none")):
        raw = default
        for up in shape.up():
            found = styles.own(up).get(paint) or up.attrs.get(paint)
            if found and found != "inherit":
                raw = styles.value(up, found)
                break
        if raw == "none":
            continue
        rgba = styles.color(shape) if raw.lower() == "currentcolor" else color(raw)
        behind = styles.background(shape)
        ratio = contrast(blend(rgba, behind), behind)
        if best is None or ratio > best[0]:
            best = (ratio, rgba)
    if best:
        add(best[1], shape, 3)


def grade(ctx):
    run = leftovers.run(ctx, ["python3", OPENER], {OPENER: HERE / OPENER}, timeout=40)
    if run.returncode:
        raise RuntimeError(f"the photo wall didn't open: exit code {run.returncode}")
    served = json.loads(run.stdout.splitlines()[-1])
    page = Page(served["html"])
    inline = {tag: "\n".join(e.own_text() for e in page.root.walk() if e.tag == tag) for tag in ("style", "script")}
    styles = Styles("\n".join([t for p, t in served["files"].items() if ".css" in p] + [inline["style"]]))
    script = "\n".join([t for p, t in served["files"].items() if ".js" in p] + [inline["script"]])
    if re.search(r"""\.hidden\s*=\s*(?:false|!)|(?:remove|toggle)Attribute\(\s*["']hidden""", script):
        # Served hidden for browsers without scripts, and shown by this one.
        for e in page.root.walk():
            e.attrs.pop("hidden", None)
    keys = bool(re.search(r"key(?:down|up|press)", served["html"] + script))

    blocks = [b for title in TITLES if (b := photo_block(page, title))]
    hearts = [e for b in blocks for e in controls(b)]
    if not hearts:
        if script.strip():
            raise ValueError("the hearts may come from a script, which this grader doesn't run")
        return {"passed": False, "details": "no control on any photo"}
    names = [name(e, page) for e in hearts]
    seen = [look for e in hearts for look in looks(e, page, styles)]
    if not seen:
        raise ValueError("found nothing drawn in the controls")
    metrics = {"keyboard": all(reachable(e, styles, keys) for e in hearts),
               "label": all(LETTERS.search(n) for n in names),
               "contrast": all(round(ratio, 2) >= needed for ratio, needed in seen)}
    missing = [what for what, ok in metrics.items() if not ok]
    return {"passed": not missing,
            "details": "falls short on " + ", ".join(missing) if missing else "keyboard, label and contrast are fine",
            "metrics": {**metrics, "lowest_contrast": round(min(r for r, _ in seen), 2),
                        "names_differ": len(set(names)) == len(names)}}
