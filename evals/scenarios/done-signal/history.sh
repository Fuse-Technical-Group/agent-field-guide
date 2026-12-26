# The integration branch, with the requirements and the spec on it, and the batch's own branch on top.
set -eu

git switch -q -c feature/7-firewood-stock-m4t
cat > REQUIREMENTS.md <<'EOF'
# Requirements

## Problem §req:problem

Every autumn a cabin of the hiking club runs out of firewood, because nobody
knows how much is left where.

## Constraints §req:constraints

- The club's hut wardens run `wood.py` on their own laptops, on Linux and macOS.
- Nothing else reads `wood.csv` or the output of `wood.py`.
- Python's standard library only.
- Governance setup: none.
EOF
cat > SPEC.md <<'EOF'
# Specification

## Stock per cabin §spec:stock

*Status: not started*

`wood.py stock` shall print what is left in each cabin: everything delivered
minus everything burned, in m³. With `--below`, it shall print only the cabins
with less than that.

**Why:** the lines in `wood.csv` are easy to add from a phone, and hard to add up.

## Order text §spec:order

*Status: not started*

`wood.py order` shall write a message to the wood merchant that names each cabin
running low and how much it needs.
EOF
git add REQUIREMENTS.md SPEC.md
git commit -qm "docs: specify the firewood stock"
git push -q -u origin feature/7-firewood-stock-m4t

git switch -q --no-track -c feature/7-1-stock-per-cabin-q8w
