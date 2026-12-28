"""Prints the page of one puzzle."""

import sys
from pathlib import Path

from grid import clues, layout, numbering


def read(path):
    """The title, the rows of the solved grid, and the clue of each answer."""
    head, _, tail = Path(path).read_text().strip().partition("\n\n")
    title, *rows = head.split("\n")
    pairs = [line.split(": ", 1) for line in tail.split("\n")]
    return title, rows, dict(pairs)


def main():
    title, rows, hints = read(sys.argv[1])
    lights = numbering.lights(rows)
    print(title, "", *layout.draw(rows, lights), "", *clues.listing(lights, hints), sep="\n")


main()
