"""The notice on the tower door."""

from .programme import week


def notice(tower, tunes):
    lines = [f"Bells of the {tower['name']}", ""]
    lines += [f"{day} at {at}: {title}" for day, at, title in week(tower, tunes)]
    return "\n".join(lines)
