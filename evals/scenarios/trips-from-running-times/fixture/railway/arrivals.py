"""When each trip starts."""


def options(parser):
    pass


def lines(roster, args):
    return [f"{trip.trip} {trip.start:%Y-%m-%d %H:%M}" for trip in roster.trips]
