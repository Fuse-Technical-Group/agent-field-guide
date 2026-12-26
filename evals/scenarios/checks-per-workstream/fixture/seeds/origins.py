"""Where the lots come from, and how many from each place."""


def options(parser):
    pass


def lines(lots, args):
    places = [lot.origin for lot in lots]
    return [f"{place} {places.count(place)}" for place in sorted(set(places))]
