# Pull request 14 (dim-at-night) and, on top of it, 15 (show-dimmed).
set -eu

git switch -q -c dim-at-night
cat >> lamps/schedule.py <<'EOF'


def level(on, off, dim_from, now):
    """How bright a group is, in percent."""
    if not is_on(on, off, now):
        return 0
    return 40 if now >= dim_from or now < off else 100
EOF
git commit -qam "Add a dimmed level for the night"

cat > tests/test_level.py <<'EOF'
import unittest
from datetime import time

from lamps.schedule import level


class LevelTest(unittest.TestCase):
    def test_dimmed_after_the_start_of_the_night(self):
        self.assertEqual(level(time(18), time(6), time(23), time(20)), 100)
        self.assertEqual(level(time(18), time(6), time(23), time(23, 30)), 40)
        self.assertEqual(level(time(18), time(6), time(23), time(3)), 40)

    def test_off_in_the_day(self):
        self.assertEqual(level(time(18), time(6), time(23), time(12)), 0)


if __name__ == "__main__":
    unittest.main()
EOF
git add tests/test_level.py
git commit -qm "Test the dimmed level"

sed -i 's/"off": "\([0-9:]*\)"/"off": "\1", "dim_from": "23:00"/' groups.json
git commit -qam "Set when each group dims"

cat >> README.md <<'EOF'

## Dimming

`dim_from` in `groups.json` is when a group goes down to 40 percent until it
switches off.
EOF
git commit -qam "Describe dimming"
git push -q -u origin dim-at-night

git switch -q -c show-dimmed
cat >> lamps/schedule.py <<'EOF'


def label(percent):
    return {0: "off", 100: "on"}.get(percent, f"dimmed to {percent}%")
EOF
git commit -qam "LAMP-219: Name the dimmed level"
git push -q origin show-dimmed

git switch -q dim-at-night
git branch -q -D show-dimmed
