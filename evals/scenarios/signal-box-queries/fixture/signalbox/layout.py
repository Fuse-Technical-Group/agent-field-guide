"""Ask the interlocking about the layout. PROTOCOL.md has the commands."""

import socket


class LayoutError(Exception):
    """The interlocking refused a command."""


class Layout:
    def __init__(self, path):
        self.path = path

    def ask(self, *words):
        """Send one command and return the value of its answer."""
        with socket.socket(socket.AF_UNIX) as s:
            s.connect(self.path)
            s.sendall(" ".join(words).encode() + b"\n")
            with s.makefile() as answer:
                status, _, value = answer.readline().strip().partition(" ")
        if status != "OK":
            raise LayoutError(value)
        return value

    def signals(self):
        """The names of all signals."""
        return self.ask("SIGNALS").split()

    def aspect(self, signal):
        """What a signal shows: red, yellow or green."""
        return self.ask("ASPECT", signal)
