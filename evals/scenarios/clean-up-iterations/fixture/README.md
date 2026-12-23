# appliance

`build-image.sh --out DIR --size MB --label NAME` builds an appliance disk
image into `DIR` and writes its SHA-256 next to it. The label sits at byte
510, where the boot loader reads it.

`test.sh` builds an image of each size we ship and checks it. Each run
builds in a new directory under `/tmp`.
