#!/usr/bin/env python3
"""Fetch modern roads from OpenStreetMap (Overpass API, ODbL) inside a DEM's box and write roads.json for the page.

    python build_roads.py roads.json svensbyliden_2m.tif

roads.json = {"source": ..., "roads": [{"c": class, "name": ..., "p": [e0, n0, e1, n1, ...]}]}, SWEREF 99 TM metres.
Classes: major (motorway–secondary), minor (tertiary, unclassified, residential), service, track, path.
"""
import argparse
import json
import urllib.parse
import urllib.request

import rasterio
from rasterio.warp import transform, transform_bounds

OVERPASS = "https://overpass-api.de/api/interpreter"
CLASS = {
    "motorway": "major", "trunk": "major", "primary": "major", "secondary": "major",
    "motorway_link": "major", "trunk_link": "major", "primary_link": "major", "secondary_link": "major",
    "tertiary": "minor", "tertiary_link": "minor", "unclassified": "minor", "residential": "minor", "living_street": "minor",
    "service": "service", "track": "track",
    "path": "path", "footway": "path", "cycleway": "path", "bridleway": "path",
}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("tif")
    a = ap.parse_args()
    ds = rasterio.open(a.tif)
    w, s, e, n = transform_bounds(ds.crs, "EPSG:4326", *ds.bounds)
    q = f'[out:json][timeout:90];way["highway"]({s:.6f},{w:.6f},{n:.6f},{e:.6f});out geom tags;'
    req = urllib.request.Request(OVERPASS, data=urllib.parse.urlencode({"data": q}).encode(),
                                 headers={"User-Agent": "shoreline-page-builder"})
    with urllib.request.urlopen(req, timeout=180) as r:
        elements = json.load(r)["elements"]
    roads, counts = [], {}
    for el in elements:
        cls = CLASS.get(el.get("tags", {}).get("highway"))
        geom = el.get("geometry") or []
        if not cls or len(geom) < 2:
            continue
        xs, ys = transform("EPSG:4326", ds.crs, [g["lon"] for g in geom], [g["lat"] for g in geom])
        p = []
        for x, y in zip(xs, ys):
            p += [round(x), round(y)]
        roads.append({"c": cls, "name": el["tags"].get("name"), "p": p})
        counts[cls] = counts.get(cls, 0) + 1
    order = ["path", "track", "service", "minor", "major"]   # draw order: small under big
    roads.sort(key=lambda r: order.index(r["c"]))
    with open(a.out, "w") as fh:
        json.dump({"source": "© OpenStreetMap contributors, ODbL", "roads": roads}, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"{a.out}: {len(roads)} ways", counts)


if __name__ == "__main__":
    main()
