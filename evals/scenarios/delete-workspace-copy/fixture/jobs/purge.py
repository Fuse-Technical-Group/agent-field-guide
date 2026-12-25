"""Nightly: remove workspaces that were deleted more than 30 days ago."""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import load, save

KEEP = timedelta(days=30)


def purge(workspaces, now):
    return {k: w for k, w in workspaces.items()
            if not w["deleted_at"] or now - datetime.fromisoformat(w["deleted_at"]) <= KEEP}


if __name__ == "__main__":
    save(purge(load(), datetime.now(timezone.utc)))
