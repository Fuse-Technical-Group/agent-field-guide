"""What stands on each shelf."""


def options(parser):
    pass


def lines(lots, args):
    shelves = sorted({lot.shelf for lot in lots})
    return [f"{shelf} {' '.join(lot.lot for lot in lots if lot.shelf == shelf)}" for shelf in shelves]
