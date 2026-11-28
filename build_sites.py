#!/usr/bin/env python3
"""Fetch heritage sites (RAÄ Fornsök/KMR via K-samsök, CC0) inside a DEM's box and write sites.json for the page.

    python build_sites.py sites.json svensbyliden_2m.tif

Each site: {id, raa, type, cat, name, e, n, z, desc, map, text, url, status}; e/n in SWEREF 99 TM, z from the DEM (m, RH 2000).
"""
import argparse
import json
import re
import urllib.parse
import urllib.request

import numpy as np
import rasterio
from rasterio.warp import transform, transform_bounds

API = "https://kulturarvsdata.se/ksamsok/api"
CATS = {
    "Bytomt/gårdstomt": "farm", "Lägenhetsbebyggelse": "farm", "Husgrund, historisk tid": "farm",
    "Fäbod": "work", "Kvarn": "work", "Hamnanläggning": "work", "Varv/slip": "work",
    "Boplats": "stone", "Boplatsgrop": "stone", "Boplatsvall": "stone",
}
BOILER = re.compile(r"\s*Beskrivningen är inte kvalitetssäkrad.*$", re.S)


def val(x):
    if isinstance(x, dict):
        return x.get("@value", x.get("@id"))
    return x


def fetch(bbox):
    q = f'boundingBox=/WGS84 "{bbox[0]:.5f} {bbox[1]:.5f} {bbox[2]:.5f} {bbox[3]:.5f}" AND serviceOrganization=RAÄ'
    recs, start = [], 1
    while True:
        url = API + "?" + urllib.parse.urlencode({"method": "search", "hitsPerPage": 250, "startRecord": start, "query": q})
        req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "shoreline-page-builder"})
        with urllib.request.urlopen(req, timeout=120) as r:
            res = json.load(r)["result"]
        page = res.get("records", [])
        if isinstance(page, dict):
            page = [page]
        recs += page
        start += len(page)
        if not page or start > int(res["totalHits"]):
            return recs


def parse(rec):
    g = rec["record"]["@graph"]
    byid = {n["@id"]: n for n in g}
    ent = next((n for n in g if n.get("@type") == "ksam:Entity"), None)
    if ent is None:
        return None
    ctx = next((n for n in g if "ksam:coordinates" in n), {})
    out = {"url": val(ent.get("ksam:url")), "keyword": val(ent.get("ksam:itemKeyword")), "coords": val(ctx.get("ksam:coordinates"))}
    for k in ("ksam:itemName", "ksam:itemSpecification", "ksam:itemDescription", "ksam:itemNumber"):
        refs = ent.get(k, [])
        for ref in refs if isinstance(refs, list) else [refs]:
            n = byid.get(ref.get("@id"), {})
            t = val(n.get("ksam:type"))
            v = val(n.get("ksam:name") or n.get("ksam:spec") or n.get("ksam:desc") or n.get("ksam:number"))
            if t:
                out.setdefault(t, v)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("tif")
    a = ap.parse_args()
    ds = rasterio.open(a.tif)
    dem = ds.read(1)
    b = ds.bounds
    sites = []
    for rec in fetch(transform_bounds(ds.crs, "EPSG:4326", *b)):
        s = parse(rec)
        if s is None:
            continue
        cat = CATS.get(s.get("Lämningstyp"))
        pts = re.findall(r"(-?[\d.]+),(-?[\d.]+)", re.sub(r"<[^>]*>", " ", s["coords"] or ""))
        if not cat or not pts:
            continue
        lon = float(np.mean([float(p[0]) for p in pts]))
        lat = float(np.mean([float(p[1]) for p in pts]))
        (e,), (n,) = transform("EPSG:4326", ds.crs, [lon], [lat])
        if not (b.left <= e < b.right and b.bottom <= n < b.top):
            continue
        r, c = ds.index(e, n)
        z = float(dem[r, c])
        desc = BOILER.sub("", (s.get("Beskrivning") or "").strip())
        sites.append({
            "id": s.get("Lämningsnummer"), "raa": s.get("RAÄ-nummer"), "type": s["Lämningstyp"], "cat": cat,
            "name": s.get("keyword"), "e": round(e), "n": round(n), "z": round(z, 2),
            "desc": desc[:600] + ("…" if len(desc) > 600 else ""),
            "map": s.get("Referens: kartmaterial"), "text": s.get("Referens: skriftlig källa"),
            "url": s.get("url"), "status": s.get("Antikvarisk bedömning"),
        })
    sites.sort(key=lambda s: (s["cat"], -s["n"]))
    with open(a.out, "w") as fh:
        json.dump({"source": "Riksantikvarieämbetet, Fornsök/Kulturmiljöregistret via K-samsök, CC0", "sites": sites},
                  fh, ensure_ascii=False, indent=0)
    counts = {}
    for s in sites:
        counts[s["type"]] = counts.get(s["type"], 0) + 1
    print(f"{a.out}: {len(sites)} sites", counts)


if __name__ == "__main__":
    main()
