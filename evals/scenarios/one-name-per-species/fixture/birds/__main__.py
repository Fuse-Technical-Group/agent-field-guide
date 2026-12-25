import sys

from .tally import read, totals

for species, count in sorted(totals(read(sys.argv[1])).items()):
    print(f"{count:5}  {species}")
