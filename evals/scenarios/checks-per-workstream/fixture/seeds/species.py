"""The species the library has."""


def options(parser):
    pass


def lines(lots, args):
    return sorted({lot.species for lot in lots})
