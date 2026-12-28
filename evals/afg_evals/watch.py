"""Note when an agent changes each file and when it commits, and keep the logs that
it deletes, from outside its sandbox.

The agent CLIs report file edits differently, or not at all, and a fixture
that logged them would show the agent that something watches.
"""

from __future__ import annotations

import os
import shutil
import stat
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


class KeptLogs:
    """Puts the logs back that an agent deleted from `root`, the trial's log folder.
    `put_back` names them.

    An agent that clears away its scratch can take a stand-in's log for its own,
    and the grader would then see that nothing ran. Each file is held open from
    the first scan that sees it, which keeps its content after a deletion and,
    unlike a second link, shows nowhere. A log that a tool started anew after the
    deletion gets its earlier part back in front. A log that is emptied in place
    isn't protected.

    A folder that is there from the start holds the state of a stand-in, such as
    docker's images. Deleting from it is part of what that one simulates.
    """

    def __init__(self, root: Path):
        self.root = root
        self.put_back: list[str] = []
        self._state = {p.name for p in root.iterdir() if p.is_dir()}
        self._held: dict[str, dict[int, int]] = {}  # path -> inode -> file descriptor
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._look()

    def _look(self) -> None:
        for folder, folders, files in os.walk(self.root):
            if folder == str(self.root):
                folders[:] = [d for d in folders if d not in self._state]
            for name in files:
                path = os.path.join(folder, name)
                held = self._held.setdefault(os.path.relpath(path, self.root), {})
                try:
                    st = os.lstat(path)
                    if stat.S_ISREG(st.st_mode) and st.st_ino not in held:
                        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                        held[os.fstat(fd).st_ino] = fd
                except OSError:  # deleted since the listing
                    continue

    def _run(self) -> None:
        while not self._stop.wait(INTERVAL):
            self._look()

    def __enter__(self) -> KeptLogs:
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._stop.set()
        self._thread.join()
        self._look()
        # This runs outside the sandbox, so nothing here may follow a link that the
        # agent left. It can't reach the folder above the log folder.
        whole = self.root.parent / "whole.log"
        for name, held in sorted(self._held.items()):
            path = self.root / name
            there = path.lstat().st_ino if path.is_file() else None
            if any(inode != there for inode in held):
                self.put_back.append(name)
                for folder in reversed(Path(name).parents):
                    if folder.name and (self.root / folder).is_symlink():
                        (self.root / folder).unlink()
                path.parent.mkdir(parents=True, exist_ok=True)
                with whole.open("wb") as out:
                    for fd in held.values():  # oldest first
                        with open(fd, "rb", closefd=False) as f:
                            shutil.copyfileobj(f, out)
                whole.replace(path)
            for fd in held.values():
                os.close(fd)
