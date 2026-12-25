# room-sign

Draws the e-paper signs next to our meeting rooms.

- `python3 sign.py 10:40` draws the sign for that time from `today.json` and
  writes `out/sign.png`. A room is busy, free, or free with a meeting that
  starts soon.
- `python3 shots.py` draws one sign of each kind and compares it with its
  picture in `shots/`. Where they differ, it writes `out/NAME-diff.png`, with
  the pixels that differ in black.
- `python3 shots.py --update` saves the signs as the new pictures, or only
  the ones you name.
