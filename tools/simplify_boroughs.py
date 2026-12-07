"""
Shrink the NYC borough boundary file for the web map.

Source: NYC Department of City Planning borough boundaries, as published at
https://github.com/dwillis/nyc-maps (boroughs.geojson, ~3 MB).

The full-detail outline has ~70,000 points. A map of the whole city doesn't
need that, so we simplify each shape to about 25 m precision, drop islands
smaller than ~0.05 km², and round coordinates to 5 decimals (~1 m).

    pip install shapely
    python tools/simplify_boroughs.py boroughs.geojson docs/map/boroughs.json
"""
import json
import sys

from shapely.geometry import MultiPolygon, mapping, shape

TOLERANCE = 0.00025      # degrees, ~25 m
MIN_AREA = 0.000005      # square degrees, ~0.05 km²


def _round(coords):
    if isinstance(coords[0], (int, float)):
        return [round(coords[0], 5), round(coords[1], 5)]
    return [_round(c) for c in coords]


def main(src, dst):
    features = []
    for f in json.load(open(src))["features"]:
        geom = shape(f["geometry"]).simplify(TOLERANCE, preserve_topology=True)
        polys = [p for p in getattr(geom, "geoms", [geom]) if p.area >= MIN_AREA]
        features.append({
            "type": "Feature",
            "properties": {"name": f["properties"]["BoroName"],
                           "code": f["properties"]["BoroCode"]},
            "geometry": {"type": "MultiPolygon",
                         "coordinates": _round(mapping(MultiPolygon(polys))["coordinates"])},
        })
    with open(dst, "w") as out:
        json.dump({"type": "FeatureCollection", "features": features}, out,
                  separators=(",", ":"))


if __name__ == "__main__":
    main(*sys.argv[1:3])
