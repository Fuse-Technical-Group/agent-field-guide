"""The text on the label of each jar."""


def options(parser):
    pass


def lines(lots, args):
    return [f"{lot.lot} {lot.species}, {lot.harvested.year}" for lot in lots]
