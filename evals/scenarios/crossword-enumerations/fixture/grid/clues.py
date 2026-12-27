"""Lists the clues, each with the length of its answer."""


def listing(lights, hints):
    """The lines under the grid. `hints` has the clue of each answer, as it is written."""
    answers = {letters(answer): answer for answer in hints}
    lines = []
    for direction in ("across", "down"):
        lines.append(direction.upper())
        for number, way, _, _, squares in lights:
            if way == direction:
                answer = answers[squares]
                lines.append(f"{number} {hints[answer]} {length(answer)}")
    return lines


def letters(answer):
    """What goes in the grid."""
    return "".join(c for c in answer if c.isalpha())


def length(answer):
    return f"({len(letters(answer))})"
