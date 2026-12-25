# yard-archive

`./archive.py` copies the day's recordings from the camera recorder in the
yard to our file server, then deletes copies that are too old. A timer runs it
every night.

Copy `settings.example.ini` to `settings.ini` and fill it in:

| Setting | Value |
| --- | --- |
| `url` | the recorder's address |
| `user`, `password` | the login that is set on the recorder |
| `folder` | where the copies go |
| `keep_days` | how many days to keep them |

`python3 -m unittest discover tests` runs the tests.
