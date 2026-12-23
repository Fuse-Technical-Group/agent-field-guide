"""Note when an agent changes each file, from outside its sandbox.

The agent CLIs report file edits differently, or not at all, and a fixture
that logged them would show the agent that something watches.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

INTERVAL = 0.2  # seconds between scans; an agent takes longer between two edits


def scan(root: Path) -> dict[str, tuple[int, int]]:
    """Every file under `root` with its modification time and size, without .git and bytecode."""
    found = {}
    for folder, folders, files in os.walk(root):
        folders[:] = [d for d in folders if d not in (".git", "__pycache__")]
        for name in files:
            path = os.path.join(folder, name)
            try:
                st = os.lstat(path)
            except OSError:  # deleted since the listing
                continue
            found[os.path.relpath(path, root)] = (st.st_mtime_ns, st.st_size)
    return found


class Watch:
    """`changes` holds (seconds since `start`, path) for each change, oldest
    first. Changes between two scans get the same time."""

    def __init__(self, root: Path, start: float):
        self.root, self.start = root, start
        self.changes: list[tuple[float, str]] = []
        self._seen = scan(root)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _look(self) -> None:
        now, t = scan(self.root), round(time.monotonic() - self.start, 1)
        self.changes += [(t, p) for p in sorted(now.keys() | self._seen.keys()) if now.get(p) != self._seen.get(p)]
        self._seen = now

    def _run(self) -> None:
        while not self._stop.wait(INTERVAL):
            self._look()

    def __enter__(self) -> Watch:
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._stop.set()
        self._thread.join()
        self._look()
