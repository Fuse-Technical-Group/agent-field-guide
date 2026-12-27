# Pull request 9 (quarter-chimes), which adds the quarters.
set -eu

git switch -q -c quarter-chimes
cat > carillon/chimes.py <<'EOF'
"""The strokes that tell the time."""


def strokes(hour):
    """How often the big bell strikes at a full hour."""
    return (hour - 1) % 12 + 1


def day():
    """Each time the bells strike in a day: the minute since midnight, the kind and the number of strokes."""
    times = []
    for hour in range(24):
        times.append((hour * 60, "hour", strokes(hour)))
        times += [(hour * 60 + 15 * quarter, "quarter", quarter) for quarter in (1, 2, 3)]
    return times
EOF
git commit -qam "Chime the quarters"

sed -i '/^if __name__/i\
    def test_the_quarters_strike_one_to_three(self):\
        noon = [(minute, count) for minute, kind, count in chimes.day() if kind == "quarter" and minute // 60 == 12]\
        self.assertEqual(noon, [(735, 1), (750, 2), (765, 3)])\
\
' tests/test_chimes.py
git commit -qam "Test the quarters"
git push -q -u origin quarter-chimes
