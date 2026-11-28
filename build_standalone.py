#!/usr/bin/env python3
"""Write one self-contained HTML file: index.html with dem.json and sites.json embedded.

    python build_standalone.py svensbyliden.html [index.html dem.json sites.json]
"""
import sys

out = sys.argv[1]
page, dem, sites = (sys.argv[2:5] + ["index.html", "dem.json", "sites.json"][len(sys.argv[2:5]):])
html = open(page, encoding="utf-8").read()
blocks = ""
for el_id, path in (("dem-data", dem), ("sites-data", sites), ("roads-data", "roads.json"), ("farms1700-data", "farms1700.json")):
    try:
        data = open(path, encoding="utf-8").read().replace("</", "<\\/")
    except FileNotFoundError:
        continue
    blocks += f'<script type="application/json" id="{el_id}">{data}</script>\n'
import base64, glob, json, os
imgs = {os.path.basename(f): "data:image/webp;base64," + base64.b64encode(open(f, "rb").read()).decode() for f in sorted(glob.glob(os.path.join(os.path.dirname(page) or ".", "*.webp")))}
if imgs:
    blocks += '<script type="application/json" id="images-data">' + json.dumps(imgs) + '</script>\n'
assert html.count('<script>\n"use strict";') == 1
open(out, "w", encoding="utf-8").write(html.replace('<script>\n"use strict";', blocks + '<script>\n"use strict";'))
print(out)
