"""The newest lot of each species."""


def options(parser):
    pass


def lines(lots, args):
    newest = {}
    for lot in sorted(lots, key=lambda lot: lot.harvested):
        newest[lot.species] = lot.lot
    return [f"{species} {newest[species]}" for species in sorted(newest)]
