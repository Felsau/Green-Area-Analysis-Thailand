"""C31: which LDD codes make up the "other" category under the tree canopy.

"other" in c31_ldd_breakdown.py = parcels whose code is not F, A3, A4 or U (and not a mix
of main groups). This script uses the same clipped raster, the same classify_lu_code and the
same pixel-centre rasterising (every parcel burned in file order, so overlaps resolve the
same way), then sums tree area per raw LU_CODE inside "other" parcels.

Usage: python -I c31_other_codes.py --province "Si Sa Ket" --raster worldcover/clip/Si_Sa_Ket.tif \
        --ldd-path ldd/Si_Sa_Ket/landuse.shp [--top 5] [--output c31-other-codes.csv]
The output keeps every code (not only the top N) so the shares can be checked; the console
prints the top N and the total, which must equal other_m2 in c31-ldd-breakdown.csv.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize

sys.path.insert(0, str(Path(__file__).resolve().parent))
import c31_ldd_breakdown as bd  # noqa: E402


def _c23_names() -> dict:
    """Thai name per code from the C23 code table (file names can be mis-encoded)."""
    ref = Path(__file__).resolve().parent.parent / "c30" / "ref" / "c23-ldd-rules.csv"
    t = pd.read_csv(ref, encoding="utf-8-sig", dtype=str)
    return dict(zip(t["code"].str.strip(), t["name_th"]))


def measure(province: str, raster: Path, ldd_path: Path, lu_field: str = "LU_CODE") -> pd.DataFrame:
    gdf = bd.load_ldd_parcels(ldd_path)
    gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty].reset_index(drop=True)
    with rasterio.open(raster) as src:
        tree = src.read(1) == bd.ESA_TREE_COVER_CLASS
        rows_area = bd._pixel_area_rows(src)
        if gdf.crs != src.crs:
            gdf = gdf.to_crs(src.crs)
        shapes = [(g, i + 1) for i, g in enumerate(gdf.geometry)]
        grid = rasterize(shapes, out_shape=(src.height, src.width), transform=src.transform,
                         fill=0, all_touched=False, dtype=np.int32)
    areas = rows_area[np.nonzero(tree)[0]]
    pid = grid[tree]
    total_tree = float(areas.sum())

    cats = gdf[lu_field].map(bd.classify_lu_code).to_numpy()
    has = pid > 0
    per_parcel = np.bincount(pid[has] - 1, weights=areas[has], minlength=len(gdf))
    is_other = cats == "other"
    desc_th = gdf["LU_DES_TH"] if "LU_DES_TH" in gdf.columns else pd.Series([""] * len(gdf))
    desc_en = gdf["LU_DES_EN"] if "LU_DES_EN" in gdf.columns else pd.Series([""] * len(gdf))
    df = pd.DataFrame({
        "code": gdf[lu_field].astype(str).str.strip().to_numpy()[is_other],
        "name_th": desc_th.astype(str).to_numpy()[is_other],
        "name_en": desc_en.astype(str).to_numpy()[is_other],
        "tree_m2": per_parcel[is_other],
    })
    df["lul2"] = (gdf["LUL2_CODE"].astype(str).to_numpy()[is_other] if "LUL2_CODE" in gdf.columns else "")
    # Group by code AND the file's English name + level-2 code, so a code whose parcels carry
    # different descriptions (a data error in the LDD file) shows as separate rows.
    out = (df.groupby(["code", "name_en", "lul2"], as_index=False, dropna=False)
             .agg(name_th_file=("name_th", "first"), tree_m2=("tree_m2", "sum")))
    out["name_c23"] = out["code"].map(_c23_names())
    other_total = float(out["tree_m2"].sum())
    out["pct_of_other"] = (out["tree_m2"] / other_total * 100).round(2) if other_total else 0.0
    out["pct_of_tree"] = (out["tree_m2"] / total_tree * 100).round(2)
    out.insert(0, "province", province)
    out["tree_m2"] = out["tree_m2"].round(2)
    return out.sort_values("tree_m2", ascending=False).reset_index(drop=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--province", required=True)
    ap.add_argument("--raster", type=Path, required=True)
    ap.add_argument("--ldd-path", type=Path, required=True)
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--output", type=Path, default=Path("c31-other-codes.csv"))
    a = ap.parse_args(argv)
    out = measure(a.province, a.raster, a.ldd_path)
    if a.output.exists():
        old = pd.read_csv(a.output, encoding="utf-8-sig", dtype={"code": str})
        out = pd.concat([old[old["province"] != a.province], out], ignore_index=True)
    out.to_csv(a.output, index=False, encoding="utf-8-sig")
    mine = out[out["province"] == a.province]
    print(f"{a.province}: other_m2={mine['tree_m2'].sum():.2f} codes={len(mine)}")
    for _, r in mine.head(a.top).iterrows():
        print(f"  {r['code']} {r['name_c23']} / file: {r['name_en']} ({r['lul2']}): "
              f"{r['pct_of_other']}% of other, {r['pct_of_tree']}% of tree")
    return 0


if __name__ == "__main__":
    sys.exit(main())
