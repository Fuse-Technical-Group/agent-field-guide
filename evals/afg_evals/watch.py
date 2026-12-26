"""Note when an agent changes each file and when it commits, from outside its sandbox.

The agent CLIs report file edits differently, or not at all, and a fixture
that logged them would show the agent that something watches.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

INTERVAL = 0.2  # seconds between scans
TICK_NS = 10_000_000  # file times come from a clock that can lag this much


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
    """`changes` holds (seconds since `start`, path) for each change, oldest first.

    One command can write a test, run it and change the code between two
    scans, so a change gets the file's own modification time. A deleted file
    has none, and a moved one keeps its old one: they get the scan's time.

    `head_moves` holds when the repo's HEAD moved: on a commit, a checkout or a
    reset. Moves between two scans count as one, at the time of the last.
    """

    def __init__(self, root: Path, start: float):
        self.root, self.start = root, start
        self.changes: list[tuple[float, str]] = []
        self.head_moves: list[float] = []
        self._scanned = time.time_ns()
        self._seen = scan(root)
        self._head = self._head_log()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _head_log(self) -> int:
        """When git last wrote to its log of HEAD, or 0 without one."""
        try:
            return (self.root / ".git" / "logs" / "HEAD").stat().st_mtime_ns
        except OSError:
            return 0

    def _look(self) -> None:
        scanned = time.time_ns()
        zero = scanned - (time.monotonic() - self.start) * 1e9  # `start` on the clock of file times
        now = scan(self.root)
        found = []
        for p in now.keys() | self._seen.keys():
            if now.get(p) != self._seen.get(p):
                fresh = p in now and now[p][0] >= self._scanned - TICK_NS
                at = now[p][0] if fresh else scanned
                found.append((round((at - zero) / 1e9, 3), p))
        self.changes += sorted(found)
        head = self._head_log()
        if head and head != self._head:
            self.head_moves.append(round((head - zero) / 1e9, 3))
        self._seen, self._scanned, self._head = now, scanned, head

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
