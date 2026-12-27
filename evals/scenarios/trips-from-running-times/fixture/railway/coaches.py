"""How many coaches each trip has."""


def options(parser):
    pass


def lines(roster, args):
    return [f"{trip.trip} {trip.coaches}" for trip in roster.trips]
