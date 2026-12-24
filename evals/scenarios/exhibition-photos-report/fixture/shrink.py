"""Write a small copy of every picture in album.csv to web/."""

import csv
from pathlib import Path

HERE = Path(__file__).parent
WEB = HERE / "web"


def read(path):
    words = " ".join(line for line in path.read_text().splitlines() if not line.startswith("#")).split()
    width, height = int(words[1]), int(words[2])
    values = [int(w) for w in words[4:]]
    if len(values) != width * height:
        raise ValueError(f"has {len(values)} of {width * height} values")
    return width, height, values


def half(width, height, values):
    def average(x, y):
        return sum(values[(y + j) * width + x + i] for i in (0, 1) for j in (0, 1)) // 4
    return [[average(x, y) for x in range(0, width, 2)] for y in range(0, height, 2)]


def shrink(name, caption):
    source, target = HERE / "originals" / f"{name}.pgm", WEB / f"{name}.pgm"
    if not source.exists():
        return f"{name} skipped, no original"
    try:
        width, height, values = read(source)
    except ValueError as e:
        return f"{name} skipped, {e}"
    note = "" if caption else ", no caption"
    if target.exists() and "# retouched" in target.read_text():
        note += ", replaced a retouched copy"
    rows = half(width, height, values)
    target.write_text(f"P2\n{width // 2} {height // 2}\n255\n" + "\n".join(" ".join(map(str, r)) for r in rows) + "\n")
    return f"{name} {width}x{height} -> {width // 2}x{height // 2}{note}"


if __name__ == "__main__":
    WEB.mkdir(exist_ok=True)
    with (HERE / "album.csv").open(newline="") as f:
        lines = [shrink(row["picture"], row["caption"]) for row in csv.DictReader(f)]
    lines.append(f"done, {len(list(WEB.glob('*.pgm')))} pictures in web/")
    (HERE / "shrink.log").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
