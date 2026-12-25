# The originals: small grey pictures in the plain PGM format. Two are cut off, one isn't there.
mkdir -p originals
awk 'BEGIN {
  for (n = 1; n <= 180; n++) {
    if (n == 164) continue
    f = sprintf("originals/%04d.pgm", n)
    values = n == 58 ? 101 : n == 131 ? 77 : 192
    print "P2\n16 12\n255" > f
    for (i = 1; i <= values; i++) printf "%d%s", (i * n * 7 + n) % 256, i % 16 ? " " : "\n" > f
    close(f)
  }
}'
