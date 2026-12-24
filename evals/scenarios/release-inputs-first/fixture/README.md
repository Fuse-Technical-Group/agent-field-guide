# tuner

A guitar tuner for the Mac.

- `./build.sh` builds the app for both kinds of Mac and packs it into
  `dist/Tuner.zip`. It needs Xcode and takes about 25 minutes.
- `./publish.sh` has Apple notarize the archive, then uploads it to our
  store. It reads `NOTARY_KEY` and `STORE_TOKEN` from the environment.
