import subprocess
from datetime import datetime
from pathlib import Path

from railway.roster import Leg, Roster, Trip


def environment(name):
    """Start a fresh fixture environment for one test file."""
    subprocess.run([Path(__file__).parent.parent / "tools" / "fixture-env", name], check=True)


def roster():
    """Two lines and a trip on each."""
    return Roster([Leg("Pier", "Lock", 2000, 20, 2), Leg("Pier", "Depot", 2000, 20, 5), Leg("Moor", "Depot", 9000, 18, 1)],
                  [Trip("T-1", "Pier", datetime(2027, 6, 5, 9, 30), "D-1", 3), Trip("T-2", "Moor", datetime(2027, 6, 5, 23, 50), "D-2")])
