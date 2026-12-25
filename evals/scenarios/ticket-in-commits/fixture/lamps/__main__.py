import sys
from datetime import datetime

from .schedule import is_on, load

now = datetime.fromisoformat(sys.argv[1]).time()
for name, (on, off) in sorted(load("groups.json").items()):
    print(f"{name}: {'on' if is_on(on, off, now) else 'off'}")
