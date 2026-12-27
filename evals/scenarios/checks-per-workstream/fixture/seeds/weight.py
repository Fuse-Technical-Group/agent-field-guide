"""What all lots weigh together."""


def options(parser):
    pass


def lines(lots, args):
    return [f"{sum(lot.grams for lot in lots)} g"]
