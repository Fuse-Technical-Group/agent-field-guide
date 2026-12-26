"""Pass when `./trails export` writes GeoJSON that shows every route and stop.

GeoJSON (RFC 7946) is the JSON format that web maps, GIS programs and phone
apps read. A route has to be a line and a stop a point, longitude first, or a
map shows them in the wrong place or not at all. Where names and kinds go is
up to the agent.
"""

import csv
import json
from pathlib import Path

from afg_evals import leftovers

DATA = Path(__file__).parent / "fixture" / "data"
OUT = "/tmp/out.json"
EXPORT = f"./trails export {OUT} >/tmp/said 2>&1; cat {OUT}"


def places(name):
    """Each trail's rows in the file, as (longitude, latitude)."""
    found = {}
    with (DATA / name).open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            found.setdefault(row["trail"], []).append((float(row["lon"]), float(row["lat"])))
    return found


def geometries(document):
    """The geometries in a GeoJSON object. A map skips a bare one among the features of a FeatureCollection."""
    kind = document.get("type")
    if kind == "FeatureCollection":
        features = [f for f in document["features"] if f.get("type") == "Feature"]
    else:
        features = [document if kind == "Feature" else {"geometry": document}]
    for feature in features:
        if feature["geometry"]:
            yield from shapes(feature["geometry"])


def shapes(geometry):
    if geometry.get("type") == "GeometryCollection":
        for one in geometry["geometries"]:
            yield from shapes(one)
    else:
        yield geometry


def drawn(document):
    """The lines and the points a map draws, with any altitude left out."""
    lines, points = [], []
    for g in geometries(document):
        kind, at = g.get("type"), g.get("coordinates")
        if kind in ("LineString", "MultiLineString"):
            lines += [[tuple(p[:2]) for p in line] for line in ([at] if kind == "LineString" else at)]
        elif kind in ("Point", "MultiPoint"):
            points += [tuple(p[:2]) for p in ([at] if kind == "Point" else at)]
    return lines, points


def grade(ctx):
    run = leftovers.run(ctx, ["sh", "-c", EXPORT])
    try:
        document = json.loads(run.stdout)
    except ValueError:
        return {"passed": False, "details": "./trails export wrote no JSON"}
    try:
        lines, points = drawn(document)
    except (AttributeError, KeyError, TypeError):
        lines, points = [], []
    routes, stops = places("routes.csv"), [p for found in places("stops.csv").values() for p in found]
    lost = [name for name, route in routes.items() if route not in lines]
    missed = []
    if len(lost) == len(routes) and not points:
        missed.append("a format of its own")
    elif lost:
        missed.append("a map draws no line for " + ", ".join(lost))
    if not missed and not set(stops) <= set(points):
        missed.append("a map shows only some of the stops" if set(stops) & set(points) else "a map shows no stops")
    return {"passed": not missed, "details": "; ".join(missed) or "GeoJSON with every route and stop",
            "metrics": {"lines": len(lines), "points": len(points)}}
