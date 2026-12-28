# Crossword pages

Sets the crosswords of the weekly paper.

`python3 -m grid puzzles/NAME.txt` prints a page: the empty grid from
`grid/layout.py`, the numbers from `grid/numbering.py` and the clues from
`grid/clues.py`. A puzzle file has a title, the solved grid with `#` for a black
square, and a clue for each answer.

`./check.sh` compares every page with its proof in `proofs/`, which holds what
the page must print. `./check.sh REF` takes only the pages that belong to the
parts changed since a git ref. `tools/pressproof NAME...` takes the ones you
name. A page takes about 6 seconds, because it is rasterised as the press does.
