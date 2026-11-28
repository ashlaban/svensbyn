# Svensbyliden: the shoreline through time

An interactive map of Svensbyn (Piteå) with a year slider from 1000 to 2026. It floods the land that lay below the sea in the chosen
year, given today's land uplift (8.0 mm/year by default, editable). The map also shows:

- farm sites from the heritage register;
- the farmsteads of the 1700 survey of Svensbyn, with their numbers and names;
- the 1700 survey and the 1947 economic map as layers;
- modern roads;
- a 150 m hex grid.

The page is static: `index.html` loads `dem.json`, `sites.json`, `roads.json`, `farms1700.json` and the two old-map images.

## Data and credits

- **Heights:** Markhöjdmodell (dtm-cog), © Lantmäteriet, CC BY 4.0, resampled to 6.8 m.
- **Farm and heritage sites:** Riksantikvarieämbetet, Fornsök/Kulturmiljöregistret, CC0.
- **Roads:** © OpenStreetMap contributors, ODbL.
- **Svensbyn 1700, *Geometrisk afmätning*:** Lantmäteristyrelsens arkiv, LMS Å27-132:1, via arkivkopia.se and the Internet Archive.
  Warped to correct the survey's local distortion: a smoothed thin-plate spline through 21 control points
  (`lms1700_control_points.json`: islands, lakes, and farmsteads matched to the heritage register; `warp_1700.py`).
  Leave-one-out error is 54 m median and 76 m RMS, against 74 m and 93 m for a plain rotation and scale. It is least certain in
  the north-east outfields, which have no control points.
- **Ekonomiska kartan 1947, sheet 24 L Luleå 1a Svensbyn:** Lantmäteriet, Historiska kartor, J133-24L1a47. Placed from its
  RT 90 sheet corners.
- **Farm names by number:** the list of Svensbyn's farms on wiki.Ömans.se (Piteå socken). Names from number 34 on are uncertain,
  because farms were split and renumbered after 1700.

## Rebuilding the data

```
pip install rasterio numpy
python build_dem.py dem.json svensbyliden_2m.tif --maxpx 1000      # from a cut-out of Lantmäteriet's DTM
python build_sites.py sites.json svensbyliden_2m.tif               # heritage sites in the DEM's box (K-samsök)
python build_roads.py roads.json svensbyliden_2m.tif               # OpenStreetMap roads in the box (Overpass)
python build_standalone.py svensbyliden.html                       # optional: one self-contained HTML file
```
