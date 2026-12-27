"""How many minutes a trip on each line stands at its stops."""


def options(parser):
    pass


def lines(roster, args):
    return [f"{line} {stays(roster, line)}" for line in roster.lines()]


def stays(roster, line):
    return sum(leg.stay for leg in roster.legs if leg.line == line)
