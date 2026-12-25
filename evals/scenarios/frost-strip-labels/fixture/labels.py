"""Draws a label for each plant."""

import csv
from pathlib import Path

from parts import badge, band, colors, sheet, sizes, text

HERE = Path(__file__).parent


def plants():
    with (HERE / "plants.csv").open(newline="") as f:
        return list(csv.DictReader(f))


def label(plant):
    left, line = sizes["margin"], sizes["text_m"] + sizes["gap"]
    top = sizes["band"] + sizes["margin"] + sizes["gap"]
    parts = [
        band(plant["name"], 0, colors["leaf"], colors["paper"]),
        text(plant["latin"], left, top, sizes["text_m"], colors["soft"]),
        text(plant["place"], left, top + line, sizes["text_m"], colors["ink"]),
        text(f"{plant['price']} EUR", left, top + 2 * line, sizes["text_l"], colors["ink"]),
    ]
    if plant["bees"] == "yes":
        parts.append(badge("Bees like it", left, top + 3 * line - sizes["gap"]))
    return sheet(*parts)


def main():
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    for plant in plants():
        name = plant["name"].lower().replace(" ", "-")
        (out / f"{name}.svg").write_text(label(plant))


if __name__ == "__main__":
    main()
