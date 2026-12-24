#!/usr/bin/env python3
"""Draw a visitor badge as an SVG image."""

import sys
import textwrap
from html import escape

WIDTH, HEIGHT = 340, 210  # a badge is 85 x 52 mm, at 4 units per mm
NAME_CHARS = 18  # what fits on a line at NAME_SIZE
NAME_SIZE = 30
COMPANY_SIZE = 16


def name_lines(name):
    """The visitor's name, broken into lines that fit the badge."""
    return textwrap.wrap(name, NAME_CHARS)


def text(line, y, size, weight="normal"):
    return (f'<text x="{WIDTH // 2}" y="{y}" font-family="DejaVu Sans Mono" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="middle">{escape(line)}</text>')


def badge(name, company):
    lines = name_lines(name)
    top = (HEIGHT - COMPANY_SIZE * 2 - len(lines) * NAME_SIZE) // 2 + NAME_SIZE
    drawn = [text(line, top + i * NAME_SIZE, NAME_SIZE, "bold") for i, line in enumerate(lines)]
    drawn.append(text(company, HEIGHT - COMPANY_SIZE, COMPANY_SIZE))
    return "\n".join([f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}">', *drawn, "</svg>"])


if __name__ == "__main__":
    print(badge(sys.argv[1], sys.argv[2]))
