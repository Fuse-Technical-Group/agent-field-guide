"""How many packets of 2 g each lot fills."""


def options(parser):
    pass


def lines(lots, args):
    return [f"{lot.lot} {packets(lot)}" for lot in lots]


def packets(lot):
    return lot.grams // 2
