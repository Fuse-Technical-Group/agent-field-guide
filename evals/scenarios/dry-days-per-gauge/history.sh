# The integration branch with the spec on it, and the batch's own branch with its work done.
set -eu

git switch -q -c feature/31-monthly-note-h8r
cat > REQUIREMENTS.md <<'EOF'
# Requirements

## Problem §req:problem

Every month someone adds up the readings of the valley's rain gauges by hand for a
note in the parish paper, and it takes an evening.

## Constraints §req:constraints

- Two volunteers run `load.sh` on their own Linux laptops.
- Nothing else reads its output.
- Python's standard library only.
- Governance setup: none.
EOF
cat > SPEC.md <<'EOF'
# Specification

## Totals per gauge §spec:totals

*Status: complete*

`load.sh MONTH` prints how many millimetres fell at each gauge in the month.

**Why:** the store already checks the readings, so the numbers come from it.

## Dry days per gauge §spec:dry-days

*Status: in progress*

`load.sh MONTH --dry` shall print how many dry days each gauge had: days with less
than 0.2 mm. A day without a reading isn't one.

**Why:** 0.2 mm is the least a gauge can show.
EOF
git add REQUIREMENTS.md SPEC.md
git commit -qm "docs: specify the numbers for the monthly note"
git push -q -u origin feature/31-monthly-note-h8r

git switch -q --no-track -c feature/31-2-dry-days-k2v
python3 - <<'EOF'
from pathlib import Path

report = Path("report.py")
text = report.read_text()
text = text.replace("def main(", '''def dry_days(rows):
    """How many days each gauge had with less than 0.2 mm."""
    days = {gauge: 0 for gauge, _, _ in rows}
    for gauge, _, mm in rows:
        days[gauge] += mm < 0.2
    return [f"{gauge} {days[gauge]}" for gauge in sorted(days)]


def main(''')
text = text.replace('''    args = parser.parse_args(argv)
    print("\\n".join(totals(read(args.file))))
''', '''    parser.add_argument("--dry", action="store_true", help="print the dry days instead of the totals")
    args = parser.parse_args(argv)
    rows = read(args.file)
    print("\\n".join(dry_days(rows) if args.dry else totals(rows)))
''')
report.write_text(text)
tests = Path("tests/test_report.py")
tests.write_text(tests.read_text().replace('''

if __name__''', '''
    def test_a_day_with_less_than_the_least_reading_is_dry(self):
        rows = [("Mill", "2026-10-01", 0.0), ("Mill", "2026-10-02", 0.2), ("Ford", "2026-10-01", 3.4)]
        self.assertEqual(report.dry_days(rows), ["Ford 0", "Mill 1"])


if __name__'''))
EOF
git commit -qam "feat: count the dry days of each gauge"
