"""C31 sensitivity input: tree area under rubber (A302) and oil palm (A303) parcels.

The main result removes every A3 + A4 code (task definition, close to the Royal Forest
Department definition). FAO FRA counts rubber-wood plantations as Forest (SRC-01 p.4 note 7), so a sensitivity variant
keeps rubber. This script measures, on the same clipped 10 m WorldCover raster and the same
pixel-centre rule as c31_ldd_breakdown.py:
- A302_pure: parcels whose every code part is A302 (rubber)
- A303_pure: parcels whose every code part is A303 (oil palm)
- A311_any: parcels with any A311 part (mangrove, per the LDD code table) - shown separately
Composite codes that mix A302 or A303 with other codes stay in the main removal (not kept).

Usage: python -I c31_crop_split.py --province "Krabi" --raster worldcover/clip/Krabi.tif \
        --ldd-path ldd/Krabi/landuse.shp --output c31-crop-split.csv
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize

sys.path.insert(0, str(Path(__file__).resolve().parent))
import c31_ldd_breakdown as bd  # noqa: E402

SPLIT = re.compile(r"[/+\s]+")
CATS = {"other": 0, "A302_pure": 1, "A303_pure": 2, "A311_any": 3}


def crop_category(raw) -> str:
    tokens = [t.strip().upper() for t in SPLIT.split(str(raw or "")) if t.strip()]
    if not tokens:
        return "other"
    if any(t.startswith("A311") for t in tokens):
        return "A311_any"
    if all(t == "A302" for t in tokens):
        return "A302_pure"
    if all(t == "A303" for t in tokens):
        return "A303_pure"
    return "other"


def measure(province: str, raster: Path, ldd_path: Path, lu_field: str = "LU_CODE") -> dict:
    gdf = bd.load_ldd_parcels(ldd_path)
    with rasterio.open(raster) as src:
        tree = src.read(1) == bd.ESA_TREE_COVER_CLASS
        rows_area = bd._pixel_area_rows(src)
        gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty]
        if gdf.crs != src.crs:
            gdf = gdf.to_crs(src.crs)
        cats = gdf[lu_field].map(crop_category).map(CATS)
        shapes = [(g, int(c)) for g, c in zip(gdf.geometry, cats) if c != 0]
        grid = rasterize(shapes, out_shape=(src.height, src.width), transform=src.transform,
                         fill=0, all_touched=False, dtype=np.uint8) if shapes else \
            np.zeros((src.height, src.width), dtype=np.uint8)
    r_idx = np.nonzero(tree)[0]
    areas = rows_area[r_idx]
    tcat = grid[tree]
    total = float(areas.sum())
    row = {"province": province, "total_tree_m2": round(total, 2)}
    for name, cid in CATS.items():
        if name == "other":
            continue
        m2 = float(areas[tcat == cid].sum())
        row[f"{name}_m2"] = round(m2, 2)
        row[f"{name}_pct"] = round(100 * m2 / total, 2) if total else 0.0
    return row


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--province", required=True)
    ap.add_argument("--raster", type=Path, required=True)
    ap.add_argument("--ldd-path", type=Path, required=True)
    ap.add_argument("--output", type=Path, default=Path("c31-crop-split.csv"))
    a = ap.parse_args(argv)
    row = measure(a.province, a.raster, a.ldd_path)
    new = pd.DataFrame([row])
    if a.output.exists():
        old = pd.read_csv(a.output, encoding="utf-8-sig")
        new = pd.concat([old[old["province"] != a.province], new], ignore_index=True)
    new.to_csv(a.output, index=False, encoding="utf-8-sig")
    print(f"{a.province}: A302 {row['A302_pure_pct']}% A303 {row['A303_pure_pct']}% "
          f"A311 {row['A311_any_pct']}% of tree area")
    return 0


if __name__ == "__main__":
    sys.exit(main())
