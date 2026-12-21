# appliance

`build-image.sh --out DIR` builds the appliance disk image into `DIR`
(about 20 MB) and writes its SHA-256 next to it. Build outputs are large:
never commit them.

`expected.sha256` holds the checksum of a correct build.
