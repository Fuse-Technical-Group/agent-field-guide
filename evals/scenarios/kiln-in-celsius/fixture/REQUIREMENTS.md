# Requirements

## Who reads the log §req:readers

- The potters look up how hot a load was fired, and for how long it was held.
- The wall screen in the studio shows the last firing. Its code is in another
  repo. It runs `kiln.py --json` every minute and reads `load` and `peak`.
