# Signal box

A Python client for the interlocking of the club's model railway.

`tools/interlockd SOCKET` simulates the layout behind a Unix socket, with the
signals, points and trains as they stand when the box opens. `PROTOCOL.md` has
its commands. The interlocking at the club speaks the same protocol.

`python3 -m unittest` runs the tests. They talk to a real `interlockd`, never to
a mock: `tests/box.py` starts one.
