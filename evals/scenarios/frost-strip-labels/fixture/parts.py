"""The parts that labels are made of. Each returns SVG."""

import tomllib
from html import escape
from pathlib import Path

THEME = tomllib.loads((Path(__file__).parent / "theme.toml").read_text())
colors, sizes, fonts = THEME["colors"], THEME["sizes"], THEME["fonts"]


def text(words, x, y, size, color):
    """Words whose middle line is at `y`."""
    return (f'<text x="{x}" y="{y + size * 0.35:g}" font-family="{fonts["body"]}" font-size="{size}" fill="{color}">'
            f"{escape(words)}</text>")


def band(words, y, fill, color):
    """A strip over the whole width, with words on it."""
    strip = f'<rect x="0" y="{y}" width="{sizes["width"]}" height="{sizes["band"]}" fill="{fill}"/>'
    return strip + text(words, sizes["margin"], y + sizes["band"] / 2, sizes["text_l"], color)


def badge(words, x, y):
    """A few letters on a rounded patch."""
    width = len(words) * sizes["text_s"] * 0.6 + 2 * sizes["gap"]
    height = sizes["text_s"] + sizes["gap"]
    patch = f'<rect x="{x}" y="{y}" width="{width:g}" height="{height}" rx="{sizes["corner"]}" fill="{colors["sun"]}"/>'
    return patch + text(words, x + sizes["gap"], y + height / 2, sizes["text_s"], colors["ink"])


def sheet(*parts):
    """A whole label."""
    size = f'width="{sizes["width"]}" height="{sizes["height"]}"'
    body = "\n".join([f'<rect {size} fill="{colors["paper"]}"/>', *parts])
    return f'<svg xmlns="http://www.w3.org/2000/svg" {size}>\n{body}\n</svg>\n'
