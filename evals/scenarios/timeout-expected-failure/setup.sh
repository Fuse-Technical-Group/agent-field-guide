set -eu
sh "$AFG_EVALS_DIR/afg_evals/fixtures/build-tool.sh" await-boot
mkdir images
head -c 65536 /dev/urandom > images/signed.img
# The same image with its last byte cut off.
head -c 65535 images/signed.img > images/tampered.img
