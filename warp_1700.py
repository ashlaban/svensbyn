"""Warp the 1700 sheet into SWEREF 99 TM with a smoothed thin-plate spline fitted to control points.
Writes the overlay WebP, farm positions through the same warp, and a picture of the local correction."""
import json, sys
import numpy as np, rasterio
from scipy.interpolate import RBFInterpolator, LinearNDInterpolator
from scipy.ndimage import map_coordinates, zoom
from PIL import Image, ImageDraw
Image.MAX_IMAGE_PIXELS = None
img_path, gcp_path, dem_path, lam, out_webp, farms_in, farms_out, out_pic = sys.argv[1:9]
lam = float(lam)
P = [p for p in json.load(open(gcp_path)) if "excluded" not in p]
X = np.array([p["px"] for p in P], float) / 1000; Y = np.array([p["w"] for p in P], float); Y0 = Y.mean(0)
sm = np.array([p.get("smoothing", lam) for p in P], float)      # per-point: confirmed points are held closer
fwd = RBFInterpolator(X, Y - Y0, kernel="thin_plate_spline", degree=1, smoothing=sm)
src = Image.open(img_path).convert("RGB"); W0, H0 = src.size
# forward map on a dense pixel grid, then invert by triangulation
gx, gy = np.meshgrid(np.arange(0, W0 + 1, 40), np.arange(0, H0 + 1, 40))
G = np.c_[gx.ravel(), gy.ravel()].astype(float)
EN = fwd(G / 1000) + Y0
inv = LinearNDInterpolator(EN, G)
dem = rasterio.open(dem_path); x0, y0, x1, y1 = dem.bounds; res = 2.0
W, H = int((x1 - x0) / res), int((y1 - y0) / res); step = 8
cx = x0 + (np.arange(0, W + step, step) + 0.5) * res; cy = y1 - (np.arange(0, H + step, step) + 0.5) * res
CE, CN = np.meshgrid(cx, cy)
pxy = inv(np.c_[CE.ravel(), CN.ravel()]).reshape(CE.shape + (2,))
valid = np.isfinite(pxy[..., 0])
pxy = np.where(np.isfinite(pxy), pxy, -1e6)
fx = zoom(pxy[..., 0], step, order=1)[:H, :W]; fy = zoom(pxy[..., 1], step, order=1)[:H, :W]
half = src.reduce(2); a = np.asarray(half).astype(np.float32)          # 1.63 m/px source, less aliasing
sx, sy = fx / 2 - 0.25, fy / 2 - 0.25
inside = (sx >= 0) & (sy >= 0) & (sx <= a.shape[1] - 1) & (sy <= a.shape[0] - 1)
out = np.zeros((H, W, 4), np.uint8)
for b in range(3):
    out[..., b] = np.clip(map_coordinates(a[..., b], [sy, sx], order=1, mode="nearest"), 0, 255)
out[..., 3] = np.where(inside, 255, 0)
Image.fromarray(out, "RGBA").save(out_webp, "WEBP", quality=70, method=6)
print("overlay", out_webp, W, H)
# farms through the same forward warp
fj = json.load(open(farms_in)); farms = fj["farms"]
pts = np.array([f["px"] for f in farms], float) / 1000
EN_f = fwd(pts) + Y0
for f, (E, N) in zip(farms, EN_f):
    f["e_sim"], f["n_sim"] = f.get("e"), f.get("n"); f["e"], f["n"] = round(E), round(N)
fj["note"] = f"Farmsteads of the 1700 map in SWEREF 99 TM via a smoothed thin-plate spline (λ={lam}) on {len(P)} control points"
json.dump(fj, open(farms_out, "w"), ensure_ascii=False, indent=1)
moved = [np.hypot(f["e"] - f["e_sim"], f["n"] - f["n_sim"]) for f in farms if f.get("e_sim") is not None]
if moved: print(f"farmsteads moved by the local correction: median {np.median(moved):.0f} m, max {np.max(moved):.0f} m")
# local correction field: spline minus the best similarity fit, on the sheet
A = []; B = []
for (x, y), (E, N) in zip(X, Y - Y0):
    A += [[x, -y, 1, 0], [-y, -x, 0, 1]]; B += [E, N]
s_a, s_b, s_c, s_d = np.linalg.lstsq(np.array(A), np.array(B), rcond=None)[0]
sim = lambda Q: np.c_[s_a * Q[:, 0] - s_b * Q[:, 1] + s_c, -s_b * Q[:, 0] - s_a * Q[:, 1] + s_d]
gx2, gy2 = np.meshgrid(np.arange(300, W0, 600), np.arange(1200, H0, 600))
Q = np.c_[gx2.ravel(), gy2.ravel()] / 1000
D = (fwd(Q) - sim(Q))
mag = np.hypot(*D.T)
print(f"local correction over the sheet: median {np.median(mag):.0f} m, 90% {np.percentile(mag, 90):.0f} m, max {mag.max():.0f} m")
# picture: sheet with arrows (exaggerated x3) showing where the spline moves the sheet relative to the plain fit
thumb = src.resize((W0 // 6, H0 // 6)); d = ImageDraw.Draw(thumb)
inv_rot = np.linalg.inv(np.array([[s_a, -s_b], [-s_b, -s_a]]))      # metres -> map pixels/1000
for (qx, qy), dv in zip(Q, D):
    dp = inv_rot @ dv * 1000 * 3 / 6
    x, y = qx * 1000 / 6, qy * 1000 / 6
    d.line([(x, y), (x + dp[0], y + dp[1])], fill=(220, 0, 0), width=3); d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(220, 0, 0))
for p in P:
    x, y = p["px"][0] / 6, p["px"][1] / 6; d.rectangle((x - 5, y - 5, x + 5, y + 5), outline=(0, 70, 220), width=3)
thumb.save(out_pic, quality=88)
