import json
import sys

from .plan import balls

name, pieces = sys.argv[1], int(sys.argv[2])
with open("patterns.json") as f:
    pattern = json.load(f)[name]
print(f"{name}: {balls(pattern['metres'] * pieces, pattern['per_ball']):.1f} balls")
