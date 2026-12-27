"""Where each line stops."""


def options(parser):
    pass


def lines(roster, args):
    return [f"{line} {' '.join(leg.to for leg in roster.legs if leg.line == line)}" for line in roster.lines()]
