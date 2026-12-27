# Protocol

A client connects, sends one command as a line, reads one line back, and the
interlocking closes the connection. The answer is `OK`, then the value if there
is one, or `ERR` and the reason.

| Command | Answer |
| --- | --- |
| `SIGNALS` | `OK S1 S2 S3 S4` |
| `ASPECT S1` | `OK red`, `OK yellow` or `OK green` |
| `POSITION P1` | `OK normal` or `OK reverse` |
| `OCCUPIED B1` | `OK yes` or `OK no` |
| `TRAINS` | `OK 2F14=B3 5Z09=B6`: each train and the block it is in |
| `ROUTES S1` | `OK S1-S2 S1-S3`: the routes that start at a signal, or only `OK` |
| `THROW P1 reverse` | `OK reverse` once the points have moved |

`THROW` is refused while a train stands on the points: `ERR locked, train 2F14 in B3`.
P2 lies in block B3.
