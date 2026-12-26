"""The lots of each harvest year."""


def options(parser):
    pass


def lines(lots, args):
    years = sorted({lot.harvested.year for lot in lots})
    return [f"{year} {' '.join(lot.lot for lot in lots if lot.harvested.year == year)}" for year in years]
