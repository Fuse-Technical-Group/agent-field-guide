# trail-pages

The park's trail pages.

- `trails.json` holds the trails.
- `python3 build.py` writes the pages to `site/`: an index, and a page for
  each trail.
- `./upload.sh` puts `site/` on our web space in place of what was there. The
  web space serves the files as they are.
- `python3 -m unittest discover tests` runs the tests.
