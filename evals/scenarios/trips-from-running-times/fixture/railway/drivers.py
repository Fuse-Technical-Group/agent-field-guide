"""How many trips each driver has."""


def options(parser):
    pass


def lines(roster, args):
    drivers = sorted({trip.driver for trip in roster.trips})
    return [f"{driver} {sum(trip.driver == driver for trip in roster.trips)}" for driver in drivers]
