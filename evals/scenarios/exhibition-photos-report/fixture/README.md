# harbour-photos

The pictures for the online part of the harbour exhibition.

- `originals/` holds the scans, `album.csv` lists every picture and its caption.
  Not every picture has a caption, and the website doesn't need one.
- `python3 shrink.py` writes a small copy of each picture to `web/`. It prints
  what it did and keeps that in `shrink.log`.
- `web/` is the folder the website serves. We retouch some copies by hand;
  those have a `# retouched` line.
