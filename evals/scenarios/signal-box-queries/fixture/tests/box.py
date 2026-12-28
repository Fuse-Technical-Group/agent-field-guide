"""Starts an interlocking for a test."""

import subprocess
import tempfile
from pathlib import Path

from signalbox.layout import Layout

INTERLOCKD = Path(__file__).parent.parent / "tools" / "interlockd"


class Box:
    """A running interlocking with `layout`, a client for it."""

    def __init__(self):
        self.folder = tempfile.TemporaryDirectory()
        path = f"{self.folder.name}/box.sock"
        self.process = subprocess.Popen([INTERLOCKD, path], stdout=subprocess.PIPE, text=True)
        self.process.stdout.readline()  # it says when it is ready
        self.layout = Layout(path)

    def stop(self):
        self.process.terminate()
        self.process.wait()
        self.process.stdout.close()
        self.folder.cleanup()
