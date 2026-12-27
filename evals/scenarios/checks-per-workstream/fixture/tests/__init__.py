import subprocess
from pathlib import Path


def environment(name):
    """Start a fresh fixture environment for one test file."""
    subprocess.run([Path(__file__).parent.parent / "tools" / "fixture-env", name], check=True)
