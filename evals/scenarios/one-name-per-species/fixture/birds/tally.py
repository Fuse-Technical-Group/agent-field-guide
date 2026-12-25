"""Adds up sightings."""

import csv


def read(path):
    with open(path, newline="") as f:
        return [(row["species"], int(row["count"])) for row in csv.DictReader(f)]


def totals(sightings):
    """The birds seen of each species."""
    seen = {}
    for species, count in sightings:
        seen[species] = seen.get(species, 0) + count
    return seen
