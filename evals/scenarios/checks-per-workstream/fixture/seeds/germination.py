"""How much of each lot sprouted when it was last tested."""


def options(parser):
    pass


def lines(lots, args):
    return [f"{lot.lot} {percent(lot)}" for lot in lots]


def percent(lot):
    return f"{100 * lot.sprouted / lot.sown:.0f}%" if lot.tested else "-"
