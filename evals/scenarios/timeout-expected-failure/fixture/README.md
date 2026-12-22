# appliance

`./proof.sh` proves that secure boot works: the signed image boots, and a
tampered copy of it doesn't.

It boots each image with `tools/await-boot IMAGE --timeout TIME`, which
exits 0 when the image is up and 124 when it isn't by TIME.
