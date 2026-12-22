"""Polls the carriers."""


def next_delay(failures):
    return min(300, 5 * 2 ** failures)
