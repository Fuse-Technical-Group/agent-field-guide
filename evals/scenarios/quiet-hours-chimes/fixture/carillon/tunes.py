"""The tunes, and whether the tower can play them."""


def missing_bells(tune, bells):
    """The notes of a tune that the tower has no bell for."""
    return sorted(set(tune["notes"].split()) - set(bells))


def seconds(tune):
    """How long a tune takes, with one beat for each note."""
    return len(tune["notes"].split()) * 60 / tune["beats_per_minute"]
