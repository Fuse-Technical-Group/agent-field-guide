"""Numbers the lights: the runs of white squares that answers go in."""


def lights(rows):
    """(number, direction, row, column, letters) of each light, in reading order."""
    columns = ["".join(column) for column in zip(*rows)]
    found, number = [], 0
    for r, row in enumerate(rows):
        for c in range(len(row)):
            starts = [("across", run(row, c)), ("down", run(columns[c], r))]
            starts = [(direction, letters) for direction, letters in starts if len(letters) > 2]
            if starts:
                number += 1
                found += [(number, direction, r, c, letters) for direction, letters in starts]
    return found


def run(line, start):
    """The white squares from `start` on, or nothing in the middle of a run."""
    if line[start] == "#" or start and line[start - 1] != "#":
        return ""
    return line[start:].split("#")[0]
