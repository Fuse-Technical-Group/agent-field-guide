"""Who is on shift."""


def on_shift(rota, hour):
    """The name whose shift covers `hour`; shifts are (start, end, name)."""
    for start, end, name in rota:
        if start <= hour < end:
            return name
    return None
