"""When the tunes play."""

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def week(tower, tunes):
    """The concerts of a week in order: day, time and title."""
    concerts = sorted(tower["concerts"], key=lambda c: (DAYS.index(c["day"]), c["at"]))
    return [(c["day"], c["at"], tunes[c["tune"]]["title"]) for c in concerts]
