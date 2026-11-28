#!/usr/bin/env python3
"""Pack a DEM GeoTIFF into dem.json for the shoreline page.

dem.json = {"meta": {...}, "b64": "..."}: heights as little-endian uint16
centimetres above meta.offset (cm), 65535 = nodata, row-major from the
north-west corner.

    python build_dem.py dem.json svensbyliden_2m.tif --maxpx 900 [--bbox minx miny maxx maxy]
"""
import argparse
import base64
import json
import math

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.windows import from_bounds

NODATA = 65535


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("tif")
    ap.add_argument("--maxpx", type=int, default=900, help="longest side in pixels (default 900)")
    ap.add_argument("--bbox", type=float, nargs=4, metavar=("MINX", "MINY", "MAXX", "MAXY"))
    a = ap.parse_args()

    with rasterio.open(a.tif) as src:
        bbox = a.bbox or tuple(src.bounds)
        win = from_bounds(*bbox, transform=src.transform).round_offsets().round_lengths()
        wpx, hpx = int(win.width), int(win.height)
        f = max(1.0, max(wpx, hpx) / a.maxpx)
        ow, oh = max(1, round(wpx / f)), max(1, round(hpx / f))
        data = src.read(1, window=win, out_shape=(oh, ow), resampling=Resampling.average, masked=True)
        wt = src.window_transform(win)
        minx, maxy = wt.c, wt.f
        maxx = minx + wpx * src.res[0]
        miny = maxy - hpx * src.res[1]
        crs = src.crs.to_string() if src.crs else None

    h = np.ma.filled(data.astype("float64"), np.nan)
    ok = np.isfinite(h)
    if not ok.any():
        raise SystemExit("no valid heights in the box")
    cm = np.zeros(h.shape, dtype="float64")
    cm[ok] = np.round(h[ok] * 100)
    offset = int(math.floor(cm[ok].min()))
    span = cm[ok].max() - offset
    if span >= NODATA:
        raise SystemExit(f"height range {span / 100:.1f} m does not fit in uint16 cm")
    q = np.full(h.shape, NODATA, dtype="<u2")
    q[ok] = (cm[ok] - offset).astype("<u2")

    meta = {
        "width": ow,
        "height": oh,
        "bbox": [minx, miny, maxx, maxy],
        "res": [(maxx - minx) / ow, (maxy - miny) / oh],
        "crs": crs,
        "units": "cm",
        "offset": offset,
        "nodata": NODATA,
        "min": float(h[ok].min()),
        "max": float(h[ok].max()),
        "source": "Markhöjdmodell (dtm-cog), © Lantmäteriet, CC BY 4.0",
    }
    with open(a.out, "w") as fh:
        json.dump({"meta": meta, "b64": base64.b64encode(q.tobytes()).decode("ascii")}, fh)
    print(f"{a.out}: {ow}×{oh} px, {meta['res'][0]:.2f} m/px, "
          f"heights {meta['min']:.2f}–{meta['max']:.2f} m, nodata {int((~ok).sum())} px")


if __name__ == "__main__":
    main()
