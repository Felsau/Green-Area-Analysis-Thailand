"""Step 2: Local overlay of WorldCover 10 m class GeoTIFF with LDD land-use parcels.

For one province at a time:
- Tree pixels = WorldCover class 10. The raster must hold only the province (every pixel
  outside it set to 0): use c31_clip_worldcover.py first.
- Parcels are reprojected to the WorldCover raster CRS.
- Each tree pixel is assigned to the parcel under its pixel centre
  (`rasterize(..., all_touched=False)`).
- Composite LU codes are split on '/', '+', or whitespace:
  - If all parts fall in different main categories -> `mixed`.
  - If all parts fall in the same main category -> counted in that category.
    A3 is shown in three rows so that A311 (mangrove, LDD code table / c23-ldd-rules.csv;
    rubber is A302) is visible on its own: the task removes every A3 code, but mangrove
    is not an economic plantation.
    `A311` = pure A311 (every part A311) · `A3_mixed_A311` = all parts in A3 with at least
    one A311 and one other A3 code (e.g. `A311/A302`) · `A3_other` = A3 with no A311.
    `A3_total = A311 + A3_mixed_A311 + A3_other`; c31_recalc.py removes A3_total.
- Writes or updates `c31-ldd-breakdown.csv` keyed by `province`.

Note: Console output uses ASCII only (Windows cp874 compatibility).
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import rasterio
from rasterio.features import rasterize

ESA_TREE_COVER_CLASS = 10
DEFAULT_OUTPUT = Path(r"<gis-w6-work>\c31\c31-ldd-breakdown.csv")

# Mutually exclusive rasterized leaf categories (1..10); 0 is reserved for no_parcel.
LEAF_CATEGORIES = [
    "F",
    "F5",
    "F6",
    "A3_other",
    "A3_mixed_A311",
    "A311",
    "A4",
    "U",
    "other",
    "mixed",
    "no_parcel",
]
CAT_TO_ID: dict[str, int] = {
    "no_parcel": 0,
    "F": 1,
    "F5": 2,
    "F6": 3,
    "A3_other": 4,
    "A311": 5,
    "A4": 6,
    "U": 7,
    "other": 8,
    "mixed": 9,
    "A3_mixed_A311": 10,
}
ID_TO_CAT: dict[int, str] = {v: k for k, v in CAT_TO_ID.items()}

REPORT_CATEGORIES = [
    "F",
    "F5",
    "F6",
    "A311",
    "A3_mixed_A311",
    "A3_other",
    "A3_total",
    "A4",
    "U",
    "other",
    "mixed",
    "no_parcel",
]

WGS84_A = 6378137.0
WGS84_B = 6356752.314245


def _classify_single_token(token: str) -> tuple[str, bool]:
    """Return (main_category, is_a311) for a single normalized LU_CODE token."""
    if token.startswith("F5"):
        return ("F5", False)
    if token.startswith("F6"):
        return ("F6", False)
    if token.startswith("F"):
        return ("F", False)
    if token == "A311" or token.startswith("A311"):
        return ("A3", True)
    if token.startswith("A3"):
        return ("A3", False)
    if token.startswith("A4"):
        return ("A4", False)
    if token.startswith("U"):
        return ("U", False)
    return ("other", False)


def classify_lu_code(raw_code: Any) -> str:
    """Classify an LDD LU_CODE (single or composite) into a leaf category.

    Composite codes are split on '/', '+', or whitespace:
    - Different main categories -> 'mixed'
    - Same main category -> that category
    - All tokens in A3: every token A311 -> 'A311'; some A311 and some other A3
      (e.g. 'A311/A302') -> 'A3_mixed_A311'; no A311 -> 'A3_other'.
      A3_total = A311 + A3_mixed_A311 + A3_other.
    """
    if raw_code is None or (isinstance(raw_code, float) and math.isnan(raw_code)):
        return "other"

    text = str(raw_code).strip().upper()
    if not text or text in {"NAN", "NONE", "NULL"}:
        return "other"

    tokens = [tok for tok in re.split(r"[/+\s]+", text) if tok]
    if not tokens:
        return "other"

    classified = [_classify_single_token(tok) for tok in tokens]
    main_cats = {mc for mc, _ in classified}

    if len(main_cats) > 1:
        return "mixed"

    only_cat = next(iter(main_cats))
    if only_cat == "A3":
        if all(is_a311 for _, is_a311 in classified):
            return "A311"
        if any(is_a311 for _, is_a311 in classified):
            return "A3_mixed_A311"
        return "A3_other"

    return only_cat


def load_ldd_parcels(ldd_path: Path, layer: str | None = None) -> gpd.GeoDataFrame:
    """Load an LDD parcel layer from a zip, folder, or vector file."""
    target: str | Path = ldd_path
    read_kwargs: dict[str, Any] = {}

    if ldd_path.is_dir():
        if layer:
            candidate_shp = ldd_path / f"{layer}.shp"
            candidate_gpkg = ldd_path / f"{layer}.gpkg"
            if candidate_shp.exists():
                target = candidate_shp
            elif candidate_gpkg.exists():
                target = candidate_gpkg
            else:
                read_kwargs["layer"] = layer
    else:
        if layer:
            read_kwargs["layer"] = layer

    gdf = pyogrio.read_dataframe(target, **read_kwargs)
    if not isinstance(gdf, gpd.GeoDataFrame):
        gdf = gpd.GeoDataFrame(gdf)
    return gdf


def _pixel_area_rows(src: rasterio.DatasetReader) -> np.ndarray:
    """Per-row pixel area in m2 (every pixel in a row has the same area), length = height.

    One value per row instead of a full height x width grid keeps memory small for
    province-sized 10 m rasters; the areas are the same as a full grid would give."""
    if src.crs is None:
        raise ValueError("Input WorldCover GeoTIFF has no CRS")

    if src.crs.is_projected:
        unit_factor = float(src.crs.linear_units_factor[1])
        px_area = abs(src.transform.a * src.transform.e) * (unit_factor ** 2)
        return np.full(src.height, px_area, dtype=np.float64)

    # Geographic CRS (e.g. EPSG:4326): compute exact WGS84 spheroid band area per row.
    dlon_rad = math.radians(abs(src.transform.a))
    rows = np.arange(src.height, dtype=np.float64)
    cols = np.zeros_like(rows)
    _, lat_top = rasterio.transform.xy(src.transform, rows - 0.5, cols, offset="center")
    _, lat_bot = rasterio.transform.xy(src.transform, rows + 0.5, cols, offset="center")
    lat1 = np.radians(np.asarray(lat_bot, dtype=np.float64))
    lat2 = np.radians(np.asarray(lat_top, dtype=np.float64))

    e2 = 1.0 - (WGS84_B ** 2) / (WGS84_A ** 2)

    def _authalic_q(sin_phi: np.ndarray) -> np.ndarray:
        e = math.sqrt(e2)
        return (1.0 - e2) * (
            sin_phi / (1.0 - e2 * sin_phi ** 2)
            - (1.0 / (2.0 * e)) * np.log((1.0 - e * sin_phi) / (1.0 + e * sin_phi))
        )

    area_per_row = (
        0.5 * (WGS84_A ** 2) * dlon_rad * np.abs(_authalic_q(np.sin(lat2)) - _authalic_q(np.sin(lat1)))
    )
    return area_per_row


def compute_ldd_breakdown(
    province: str,
    raster_path: Path,
    ldd_path: Path,
    ldd_year: int,
    layer: str | None = None,
    lu_field: str = "LU_CODE",
) -> dict[str, Any]:
    """Overlay WorldCover 10 m tree pixels with LDD parcels for one province."""
    if not province or not province.strip():
        raise ValueError("province must be non-empty")

    gdf = load_ldd_parcels(ldd_path, layer=layer)
    if lu_field not in gdf.columns:
        raise ValueError(
            f"Field '{lu_field}' not found in LDD layer. Available: {list(gdf.columns)}"
        )

    with rasterio.open(raster_path) as src:
        if src.crs is None:
            raise ValueError(f"Raster {raster_path} has no CRS")
        wc = src.read(1)
        tree_mask = wc == ESA_TREE_COVER_CLASS
        area_rows = _pixel_area_rows(src)

        valid_gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty].copy()
        if len(valid_gdf) > 0:
            if valid_gdf.crs is None:
                raise ValueError("LDD parcel layer has no CRS")
            if valid_gdf.crs != src.crs:
                valid_gdf = valid_gdf.to_crs(src.crs)

            cats = valid_gdf[lu_field].map(classify_lu_code)
            cat_ids = cats.map(CAT_TO_ID).astype(np.uint8)
            shapes = [
                (geom, int(cid))
                for geom, cid in zip(valid_gdf.geometry, cat_ids)
                if geom is not None and not geom.is_empty
            ]
        else:
            shapes = []

        if shapes:
            # all_touched=False assigns each pixel by its pixel centre point.
            parcel_grid = rasterize(
                shapes=shapes,
                out_shape=(src.height, src.width),
                transform=src.transform,
                fill=CAT_TO_ID["no_parcel"],
                all_touched=False,
                dtype=np.uint8,
            )
        else:
            parcel_grid = np.full(
                (src.height, src.width), CAT_TO_ID["no_parcel"], dtype=np.uint8
            )

    tree_cats = parcel_grid[tree_mask]
    tree_areas = area_rows[np.nonzero(tree_mask)[0]]
    total_pixels = int(tree_cats.size)
    total_m2 = float(tree_areas.sum())

    leaf_pixels: dict[str, int] = {}
    leaf_m2: dict[str, float] = {}
    for cat in LEAF_CATEGORIES:
        cid = CAT_TO_ID[cat]
        sel = tree_cats == cid
        leaf_pixels[cat] = int(np.count_nonzero(sel))
        leaf_m2[cat] = float(tree_areas[sel].sum())

    counts = dict(leaf_pixels)
    areas = dict(leaf_m2)
    counts["A3_total"] = leaf_pixels["A3_other"] + leaf_pixels["A3_mixed_A311"] + leaf_pixels["A311"]
    areas["A3_total"] = leaf_m2["A3_other"] + leaf_m2["A3_mixed_A311"] + leaf_m2["A311"]

    row: dict[str, Any] = {
        "province": province,
        "ldd_year": int(ldd_year),
        "total_tree_pixels": total_pixels,
        "total_tree_m2": round(total_m2, 2),
    }
    for cat in REPORT_CATEGORIES:
        px = counts[cat]
        m2 = areas[cat]
        pct = (m2 / total_m2) * 100.0 if total_m2 > 0 else 0.0
        row[f"{cat}_pixels"] = px
        row[f"{cat}_m2"] = round(m2, 2)
        row[f"{cat}_pct"] = round(pct, 2)

    return row


def upsert_breakdown_csv(output_path: Path, row: dict[str, Any]) -> pd.DataFrame:
    """Write or update c31-ldd-breakdown.csv keyed by province."""
    columns = ["province", "ldd_year", "total_tree_pixels", "total_tree_m2"]
    for cat in REPORT_CATEGORIES:
        columns.extend([f"{cat}_pixels", f"{cat}_m2", f"{cat}_pct"])

    new_df = pd.DataFrame([row], columns=columns)
    if output_path.exists():
        existing = pd.read_csv(output_path, encoding="utf-8-sig")
        existing = existing[existing["province"] != row["province"]]
        combined = pd.concat([existing, new_df], ignore_index=True)
    else:
        combined = new_df

    combined = combined[columns]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(output_path, index=False, encoding="utf-8-sig")
    return combined


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Overlay WorldCover 10 m tree pixels with LDD parcels for one province."
    )
    parser.add_argument("--province", required=True, help="Province name key.")
    parser.add_argument(
        "--raster", required=True, type=Path, help="Path to WorldCover 10 m GeoTIFF."
    )
    parser.add_argument(
        "--ldd-path",
        required=True,
        type=Path,
        help="Path to LDD parcel zip, folder, or vector file.",
    )
    parser.add_argument(
        "--layer", default=None, help="Optional layer name inside LDD source."
    )
    parser.add_argument(
        "--lu-field",
        default="LU_CODE",
        help="Land use code field name (default: LU_CODE).",
    )
    parser.add_argument(
        "--ldd-year", required=True, type=int, help="LDD parcel data year."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Output CSV path (default: {DEFAULT_OUTPUT}).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        row = compute_ldd_breakdown(
            province=args.province,
            raster_path=args.raster,
            ldd_path=args.ldd_path,
            ldd_year=args.ldd_year,
            layer=args.layer,
            lu_field=args.lu_field,
        )
        upsert_breakdown_csv(args.output, row)
        print(
            f"{row['province']} (LDD {row['ldd_year']}): "
            f"{row['total_tree_pixels']} tree px ({row['total_tree_m2']:.2f} m2) -> {args.output}"
        )
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
