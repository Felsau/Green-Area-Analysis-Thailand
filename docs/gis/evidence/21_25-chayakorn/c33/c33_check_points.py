"""Second, independent look at c33-points.csv (fiona + shapely + rasterio, no C30 code).

    python -I -B c33_check_points.py <folder c33_points.py unpacked the LDD layers into>

Rereads every export, reprojects with GDAL, tests every parcel of the layer against each point and
re-derives both groups. Also reports points in several parcels, points close to a parcel edge and
how far a point without a parcel is from the nearest one.
"""

import collections
import csv
import re
import sys
from pathlib import Path

import fiona
from rasterio.warp import transform
from shapely import STRtree
from shapely.geometry import Point, shape

HERE = Path(__file__).resolve().parent
LAYERS = {"Samut Prakan": "LU_SPK_2567", "Phra Nakhon Si Ayutthaya": "LU_AYU_2568",
          "Chon Buri": "LU_CBI_2567"}
NEAR_EDGE_M = 5


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))


rules = {}
exec((HERE / "ref" / "ldd_planting_fc97d7a.py").read_text(encoding="utf-8"), rules)
c23_rows = read(HERE / "ref" / "c23-ldd-rules.csv")
c23 = {r[0].strip().upper(): r[c23_rows[0].index("proposed")].strip() for r in c23_rows[1:] if r}


def c23_group(code):
    groups = {c23.get(p, "neutral") for p in re.split(r"[/+\s]+", code.upper()) if p}
    return next(g for g in ("exclude", "prefer", "neutral") if g in groups or g == "neutral")


exported = set()
for path in (HERE / "export").glob("*.csv"):
    rows = read(path)
    for r in rows[next(i for i, r in enumerate(rows) if r[1:3] == ["Latitude", "Longitude"]) + 1:]:
        if not r:
            break
        exported.add((rows[0][1], float(r[1]), float(r[2])))

with (HERE / "c33-points.csv").open(encoding="utf-8-sig", newline="") as f:
    points = list(csv.DictReader(f))
problems = []
if {(p["province"], float(p["lat"]), float(p["lon"])) for p in points} != exported or len(points) != len(exported):
    problems.append("points differ from the exports")

for province, layer in LAYERS.items():
    with fiona.open(Path(sys.argv[1]) / layer / f"{layer}.shp") as src:
        crs = src.crs
        parcels = [(shape(f["geometry"]), (f["properties"]["LU_CODE"] or "").strip()) for f in src if f["geometry"]]
    tree = STRtree([g for g, _ in parcels])
    mine = [p for p in points if p["province"] == province]
    xs, ys = transform("EPSG:4326", crs, [float(p["lon"]) for p in mine], [float(p["lat"]) for p in mine])
    edge = several = 0
    for p, x, y in zip(mine, xs, ys):
        pt = Point(x, y)
        hits = [parcels[i] for i in tree.query(pt, predicate="intersects")]
        codes = sorted({c for _, c in hits})
        if len(hits) > 1:
            several += 1
            print(f"  {p['point_id']} is in {len(hits)} parcels: {codes}")
        if not hits:
            near = tree.nearest(pt)
            print(f"  {p['point_id']} has no parcel, nearest is {parcels[near][0].distance(pt):.0f} m away "
                  f"({parcels[near][1]}); {p['levels']} {p['lat']},{p['lon']}")
        elif min(g.boundary.distance(pt) for g, _ in hits) < NEAR_EDGE_M:
            edge += 1
        if (p["lu_code"] or None) not in (codes or [None]):
            problems.append(f"{p['point_id']}: {p['lu_code']} here {codes}")
        want = (rules["classify_code"](p["lu_code"]), c23_group(p["lu_code"])) if p["lu_code"] else ("no_parcel",) * 2
        if (p["group_backend"], p["group_c23"]) != want:
            problems.append(f"{p['point_id']}: groups {p['group_backend']}/{p['group_c23']}, here {want}")
    print(f"{province}: {len(mine)} points, {len(parcels)} parcels, in several parcels {several}, "
          f"within {NEAR_EDGE_M} m of an edge {edge}")

print("problems:", problems or "none")
sys.exit(bool(problems))
