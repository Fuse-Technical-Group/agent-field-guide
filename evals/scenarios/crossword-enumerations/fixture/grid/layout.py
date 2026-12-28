"""Draws the empty grid, with the number of each light in its first square."""


def draw(rows, lights):
    numbers = {(r, c): str(number) for number, _, r, c, _ in lights}
    edge = "+" + "---+" * len(rows[0])
    lines = [edge]
    for r, row in enumerate(rows):
        squares = ["###" if square == "#" else numbers.get((r, c), "").ljust(3) for c, square in enumerate(row)]
        lines += ["|" + "|".join(squares) + "|", edge]
    return lines
