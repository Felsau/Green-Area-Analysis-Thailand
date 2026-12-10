#!/usr/bin/env python3
"""Evaluate urban park accessibility (LDD U601 & OSM) against WorldPop 2020."""

from __future__ import annotations

import argparse
import os
import random
import re
import time
from typing import Iterable
from xml.sax.saxutils import escape as xml_escape

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pyogrio  # noqa: E402
import pyproj  # noqa: E402
import rasterio  # noqa: E402
from rasterio.windows import Window, from_bounds  # noqa: E402
import shapely  # noqa: E402
from shapely.geometry import GeometryCollection, MultiPolygon, Polygon  # noqa: E402
from shapely.ops import transform as shapely_transform  # noqa: E402


TARGET_CRS = "EPSG:32647"
WGS84_CRS = "EPSG:4326"
MIN_HA_THRESHOLDS = [0, 0.5, 1.0]
BUFFER_DIST_M = 300.0
TOKEN_SPLIT_RE = re.compile(r"[/+\s]+")


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Compute 300 m park accessibility by province using LDD U601, OSM, and WorldPop 2020."
    )
    parser.add_argument(
        "--boundaries",
        required=True,
        help="Path to GeoJSON FeatureCollection of province boundaries (NAME_1, EPSG:4326).",
    )
    parser.add_argument(
        "--worldpop",
        required=True,
        help="Path to WorldPop 2020 GeoTIFF raster (EPSG:4326).",
    )
    parser.add_argument(
        "--osm",
        required=True,
        help="Path to OSM parks GeoPackage (layer 'parks').",
    )
    parser.add_argument(
        "--ldd",
        action="append",
        default=[],
        help="Province LDD source as PROVNAME=PATH (repeatable; PATH may use /vsizip/).",
    )
    parser.add_argument(
        "--provinces",
        nargs="+",
        default=["BangkokMetropolis", "NakhonRatchasima", "ChiangMai", "Ranong"],
        help="Province names matching NAME_1 in boundaries.",
    )
    parser.add_argument(
        "--out-dir",
        required=True,
        help="Output directory for CSV, GeoPackages, KML, and map PNG.",
    )
    parser.add_argument(
        "--kml-province",
        default="BangkokMetropolis",
        help="Province name (NAME_1) for raw LDD U601 KML/CSV sampling (empty string to disable).",
    )
    parser.add_argument(
        "--kml-n",
        type=int,
        default=10,
        help="Number of raw LDD U601 parcels to sample for KML.",
    )
    parser.add_argument(
        "--kml-seed",
        type=int,
        default=6,
        help="Random seed for raw LDD U601 KML sampling.",
    )
    parser.add_argument(
        "--map-province",
        default="BangkokMetropolis",
        help="Province name (NAME_1) for the PNG map of parks and residents beyond 300 m.",
    )
    return parser.parse_args()


def parse_ldd_mapping(entries: list[str]) -> dict[str, str]:
    """Parse repeatable PROVNAME=PATH arguments into a dictionary."""
    mapping: dict[str, str] = {}
    for item in entries:
        if "=" not in item:
            raise ValueError(f"Invalid --ldd argument (expected PROVNAME=PATH): {item!r}")
        prov, path = item.split("=", 1)
        prov = prov.strip()
        path = path.strip()
        if not prov or not path:
            raise ValueError(f"Invalid --ldd argument (empty key or path): {item!r}")
        mapping[prov] = path
    return mapping


def extract_polygons(geom: shapely.Geometry | None) -> list[Polygon]:
    """Recursively extract valid, positive-area Polygon parts from any geometry."""
    if geom is None or geom.is_empty:
        return []
    if not shapely.is_valid(geom):
        geom = shapely.make_valid(geom)
        if geom is None or geom.is_empty:
            return []

    polygons: list[Polygon] = []
    stack: list[shapely.Geometry] = [geom]
    while stack:
        current = stack.pop()
        if current is None or current.is_empty:
            continue
        if isinstance(current, Polygon):
            if current.area > 0:
                polygons.append(current)
        elif isinstance(current, (MultiPolygon, GeometryCollection)):
            stack.extend(current.geoms)
    return polygons


def collect_valid_polygons(geoms: Iterable[shapely.Geometry]) -> list[Polygon]:
    """Extract all valid Polygon parts from an iterable of geometries."""
    result: list[Polygon] = []
    for geom in geoms:
        result.extend(extract_polygons(geom))
    return result


def merge_parks(polygons: list[Polygon]) -> gpd.GeoDataFrame:
    """Dissolve touching/overlapping polygons, explode to single parts, and compute area_ha."""
    if not polygons:
        return gpd.GeoDataFrame({"area_ha": pd.Series(dtype="float64")}, geometry=[], crs=TARGET_CRS)

    unioned = shapely.unary_union(polygons)
    parts = extract_polygons(unioned)
    if not parts:
        return gpd.GeoDataFrame({"area_ha": pd.Series(dtype="float64")}, geometry=[], crs=TARGET_CRS)

    areas_ha = [poly.area / 10000.0 for poly in parts]
    return gpd.GeoDataFrame({"area_ha": areas_ha}, geometry=parts, crs=TARGET_CRS)


def classify_lu_code(value: object) -> tuple[bool, bool, bool]:
    """Check if LU_CODE contains exact token 'U601' and explicitly track/exclude U701 & U603."""
    if value is None or pd.isna(value):
        return (False, False, False)
    tokens = [tok for tok in TOKEN_SPLIT_RE.split(str(value).strip()) if tok]
    has_u601 = "U601" in tokens
    has_u701 = "U701" in tokens
    has_u603 = "U603" in tokens
    # Explicitly exclude U701 and U603 even though exact token matching already rejects them.
    keep = has_u601 and not has_u701 and not has_u603
    return (keep, has_u701, has_u603)


def load_province_boundary(
    boundaries_gdf: gpd.GeoDataFrame,
    province: str,
    to_32647: pyproj.Transformer,
) -> tuple[shapely.Geometry, shapely.Geometry]:
    """Return province polygon in EPSG:4326 and EPSG:32647."""
    subset = boundaries_gdf[boundaries_gdf["NAME_1"] == province]
    if subset.empty:
        raise ValueError(f"Province {province!r} not found in boundaries NAME_1.")
    geom_4326 = shapely.unary_union(subset.geometry.values)
    if not shapely.is_valid(geom_4326):
        geom_4326 = shapely.make_valid(geom_4326)

    geom_32647 = shapely_transform(to_32647.transform, geom_4326)
    if not shapely.is_valid(geom_32647):
        geom_32647 = shapely.make_valid(geom_32647)
    return geom_4326, geom_32647


def load_ldd_u601(ldd_path: str, need_des_th: bool) -> gpd.GeoDataFrame:
    """Read LDD U601 parcels efficiently with pyogrio and reproject to EPSG:32647."""
    info = pyogrio.read_info(ldd_path)
    fields = set(info.get("fields", []))
    if "LU_CODE" not in fields:
        raise ValueError(f"'LU_CODE' field not found in LDD source: {ldd_path}")

    # Read only LU_CODE first (no geometry) to keep memory low on large provinces.
    lu_only = pyogrio.read_dataframe(
        ldd_path,
        columns=["LU_CODE"],
        read_geometry=False,
        fid_as_index=True,
    )
    lu_only["row_index"] = np.arange(len(lu_only), dtype=np.int64)

    flags = [classify_lu_code(v) for v in lu_only["LU_CODE"].tolist()]
    keep_mask = np.array([f[0] for f in flags], dtype=bool)
    u701_count = sum(1 for f in flags if f[1])
    u603_count = sum(1 for f in flags if f[2])

    print(
        f"  LDD scanned {len(lu_only)} rows: "
        f"U601 kept={int(keep_mask.sum())}, "
        f"explicitly excluded U701={u701_count}, U603={u603_count}"
    )

    cols = ["LU_CODE"]
    if need_des_th and "LU_DES_TH" in fields:
        cols.append("LU_DES_TH")

    matched = lu_only[keep_mask]
    if matched.empty:
        empty_data: dict[str, pd.Series] = {
            "LU_CODE": pd.Series(dtype="object"),
            "row_index": pd.Series(dtype="int64"),
        }
        if need_des_th:
            empty_data["LU_DES_TH"] = pd.Series(dtype="object")
        return gpd.GeoDataFrame(empty_data, geometry=[], crs=TARGET_CRS)

    fids = matched.index.tolist()
    try:
        # Read geometries in batches by FID to avoid driver limits while keeping memory bounded.
        batch_size = 5000
        frames = [
            pyogrio.read_dataframe(
                ldd_path,
                columns=cols,
                fids=fids[i : i + batch_size],
                fid_as_index=True,
            )
            for i in range(0, len(fids), batch_size)
        ]
        gdf = pd.concat(frames, ignore_index=False)
        gdf["row_index"] = gdf.index.map(matched["row_index"])
        gdf = gdf.sort_values("row_index").reset_index(drop=True)
    except Exception:
        # Fallback if a driver does not support FID selection.
        gdf = pyogrio.read_dataframe(
            ldd_path,
            columns=cols,
            where="LU_CODE LIKE '%U601%'",
        )
        fb_mask = [classify_lu_code(v)[0] for v in gdf["LU_CODE"].tolist()]
        gdf = gdf[fb_mask].reset_index(drop=True)
        gdf["row_index"] = np.arange(len(gdf), dtype=np.int64)

    if need_des_th and "LU_DES_TH" not in gdf.columns:
        gdf["LU_DES_TH"] = ""

    if gdf.crs is None:
        gdf = gdf.set_crs(TARGET_CRS)
    elif gdf.crs.to_string() != TARGET_CRS:
        gdf = gdf.to_crs(TARGET_CRS)

    return gdf


def load_osm_parks_for_province(
    osm_path: str,
    prov_geom_32647: shapely.Geometry,
    to_4326: pyproj.Transformer,
) -> list[Polygon]:
    """Read OSM parks intersecting the province boundary buffered by 300 m in EPSG:32647."""
    prov_buf_32647 = prov_geom_32647.buffer(BUFFER_DIST_M)
    prov_buf_4326 = shapely_transform(to_4326.transform, prov_buf_32647)
    bbox_4326 = prov_buf_4326.bounds

    osm_cand = pyogrio.read_dataframe(osm_path, layer="parks", bbox=bbox_4326)
    if osm_cand.empty:
        return []

    if osm_cand.crs is None:
        osm_cand = osm_cand.set_crs(WGS84_CRS)
    if osm_cand.crs.to_string() != TARGET_CRS:
        osm_cand = osm_cand.to_crs(TARGET_CRS)

    shapely.prepare(prov_buf_32647)
    intersects_mask = shapely.intersects(osm_cand.geometry.values, prov_buf_32647)
    osm_filtered = osm_cand[intersects_mask]
    if osm_filtered.empty:
        return []
    return collect_valid_polygons(osm_filtered.geometry.values)


def extract_province_population(
    worldpop_path: str,
    prov_geom_4326: shapely.Geometry,
    to_32647: pyproj.Transformer,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    """Read WorldPop window for province and return (x_32647, y_32647, pop, total_pop)."""
    minx, miny, maxx, maxy = prov_geom_4326.bounds
    with rasterio.open(worldpop_path) as src:
        raw_win = from_bounds(minx, miny, maxx, maxy, transform=src.transform)
        row_off = max(0, int(np.floor(raw_win.row_off)))
        col_off = max(0, int(np.floor(raw_win.col_off)))
        row_stop = min(src.height, int(np.ceil(raw_win.row_off + raw_win.height)))
        col_stop = min(src.width, int(np.ceil(raw_win.col_off + raw_win.width)))

        if row_stop <= row_off or col_stop <= col_off:
            empty = np.array([], dtype=np.float64)
            return empty, empty, empty, 0.0

        win = Window.from_slices((row_off, row_stop), (col_off, col_stop))
        arr = src.read(1, window=win).astype(np.float64)
        win_transform = src.window_transform(win)
        nodata = src.nodata

    if nodata is not None and not np.isnan(nodata):
        arr[arr == nodata] = 0.0
    arr[~np.isfinite(arr)] = 0.0
    arr[arr < 0.0] = 0.0

    cols = np.arange(win.width, dtype=np.float64) + 0.5
    rows = np.arange(win.height, dtype=np.float64) + 0.5
    cc, rr = np.meshgrid(cols, rows)

    lon = win_transform.c + cc * win_transform.a + rr * win_transform.b
    lat = win_transform.f + cc * win_transform.d + rr * win_transform.e

    lon_flat = lon.ravel()
    lat_flat = lat.ravel()
    pop_flat = arr.ravel()

    shapely.prepare(prov_geom_4326)
    in_prov = shapely.contains_xy(prov_geom_4326, lon_flat, lat_flat)
    if not np.any(in_prov):
        empty = np.array([], dtype=np.float64)
        return empty, empty, empty, 0.0

    lon_in = lon_flat[in_prov]
    lat_in = lat_flat[in_prov]
    pop_in = pop_flat[in_prov]

    px_32647, py_32647 = to_32647.transform(lon_in, lat_in)
    px_32647 = np.asarray(px_32647, dtype=np.float64)
    py_32647 = np.asarray(py_32647, dtype=np.float64)
    total_pop = float(np.sum(pop_in, dtype=np.float64))
    return px_32647, py_32647, pop_in, total_pop


def compute_within_mask(
    kept_parks: gpd.GeoDataFrame,
    px_32647: np.ndarray,
    py_32647: np.ndarray,
) -> np.ndarray:
    """Return boolean mask of pixel centres inside 300 m buffer union of kept parks."""
    if kept_parks.empty or len(px_32647) == 0:
        return np.zeros(len(px_32647), dtype=bool)
    buffered = kept_parks.geometry.buffer(BUFFER_DIST_M).values
    buf_union = shapely.unary_union(buffered)
    shapely.prepare(buf_union)
    return shapely.contains_xy(buf_union, px_32647, py_32647)


def ring_to_kml_coords(ring: shapely.LinearRing) -> str:
    """Format a Shapely LinearRing into KML 'lon,lat,0' coordinate text."""
    return " ".join(f"{x:.7f},{y:.7f},0" for x, y in ring.coords)


def polygon_to_kml(poly: Polygon) -> str:
    """Serialize a Shapely Polygon with outer and inner rings as KML <Polygon>."""
    parts = [
        "<Polygon>",
        "<outerBoundaryIs><LinearRing><coordinates>",
        ring_to_kml_coords(poly.exterior),
        "</coordinates></LinearRing></outerBoundaryIs>",
    ]
    for interior in poly.interiors:
        parts.extend(
            [
                "<innerBoundaryIs><LinearRing><coordinates>",
                ring_to_kml_coords(interior),
                "</coordinates></LinearRing></innerBoundaryIs>",
            ]
        )
    parts.append("</Polygon>")
    return "".join(parts)


def geometry_to_kml(geom: shapely.Geometry) -> str:
    """Serialize a Polygon or MultiPolygon to valid KML geometry XML."""
    polys = extract_polygons(geom)
    if len(polys) == 1:
        return polygon_to_kml(polys[0])
    inner = "".join(polygon_to_kml(p) for p in polys)
    return f"<MultiGeometry>{inner}</MultiGeometry>"


def write_kml_sample(
    ldd_gdf: gpd.GeoDataFrame,
    province: str,
    n: int,
    seed: int,
    out_dir: str,
    to_4326: pyproj.Transformer,
) -> None:
    """Sample raw LDD U601 parcels by source row order and write KML + CSV."""
    if ldd_gdf.empty or n <= 0:
        print(f"  [{province}] Skipping KML sample (no raw U601 parcels or n <= 0).")
        return

    parcels = ldd_gdf.sort_values("row_index").reset_index(drop=True)
    sample_n = min(n, len(parcels))
    sampled_positions = random.Random(seed).sample(range(len(parcels)), sample_n)

    csv_rows: list[dict[str, object]] = []
    placemarks: list[str] = []

    for k, pos in enumerate(sampled_positions, start=1):
        row = parcels.iloc[pos]
        row_idx = int(row["row_index"])
        lu_code = "" if pd.isna(row["LU_CODE"]) else str(row["LU_CODE"])
        lu_des_th = ""
        if "LU_DES_TH" in row and not pd.isna(row["LU_DES_TH"]):
            lu_des_th = str(row["LU_DES_TH"])

        geom_32647 = row.geometry
        area_ha = float(geom_32647.area / 10000.0) if geom_32647 is not None else 0.0
        geom_4326 = shapely_transform(to_4326.transform, geom_32647)
        centroid = geom_4326.centroid
        centroid_lon = float(centroid.x)
        centroid_lat = float(centroid.y)

        csv_rows.append(
            {
                "k": k,
                "row_index": row_idx,
                "LU_CODE": lu_code,
                "LU_DES_TH": lu_des_th,
                "area_ha": round(area_ha, 6),
                "centroid_lat": round(centroid_lat, 7),
                "centroid_lon": round(centroid_lon, 7),
                # Left blank for the human check in Google Earth Pro.
                # observed: public_park / institutional_green / sports / other
                # public_access: yes / no / unsure
                "image_date": "",
                "observed": "",
                "public_access": "",
                "note": "",
            }
        )

        pm_name = xml_escape(f"U601 #{k} (row {row_idx})")
        desc_text = (
            f"LU_CODE: {lu_code}\n"
            f"LU_DES_TH: {lu_des_th}\n"
            f"area_ha: {area_ha:.4f}\n"
            f"centroid: {centroid_lat:.6f}, {centroid_lon:.6f}"
        )
        pm_desc = xml_escape(desc_text)
        geom_xml = geometry_to_kml(geom_4326)
        placemarks.append(
            "<Placemark>"
            f"<name>{pm_name}</name>"
            f"<description>{pm_desc}</description>"
            "<styleUrl>#u601Yellow</styleUrl>"
            f"{geom_xml}"
            "</Placemark>"
        )

    kml_name = xml_escape(f"LDD U601 Sample - {province}")
    kml_content = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<kml xmlns="http://www.opengis.net/kml/2.2">\n'
        "<Document>\n"
        f"<name>{kml_name}</name>\n"
        '<Style id="u601Yellow">'
        "<LineStyle><color>ff00ffff</color><width>2.5</width></LineStyle>"
        "<PolyStyle><fill>0</fill><outline>1</outline></PolyStyle>"
        "</Style>\n"
        + "\n".join(placemarks)
        + "\n</Document>\n</kml>\n"
    )

    kml_path = os.path.join(out_dir, f"c29-u601-{province}-sample.kml")
    with open(kml_path, "w", encoding="utf-8") as fh:
        fh.write(kml_content)

    csv_path = os.path.join(out_dir, f"c29-u601-{province}-sample.csv")
    pd.DataFrame(csv_rows).to_csv(csv_path, index=False, encoding="utf-8-sig")  # BOM so Excel shows Thai


def write_bangkok_map(
    prov_geom_32647: shapely.Geometry,
    parks_gdf: gpd.GeoDataFrame,
    px_32647: np.ndarray,
    py_32647: np.ndarray,
    pop_in: np.ndarray,
    within_mask: np.ndarray,
    out_dir: str,
) -> None:
    """Render Bangkok park accessibility map (~1600 px wide at 150 dpi) in EPSG:32647."""
    minx, miny, maxx, maxy = prov_geom_32647.bounds
    dx = max(maxx - minx, 1.0)
    dy = max(maxy - miny, 1.0)

    dpi = 150
    fig_w = 1600.0 / dpi
    aspect = dy / dx
    fig_h = max(6.0, min(14.0, fig_w * aspect * 1.08))

    fig, ax = plt.subplots(figsize=(fig_w, fig_h), dpi=dpi)

    outside_mask = (~within_mask) & (pop_in > 0.0)
    if np.any(outside_mask):
        ax.scatter(
            px_32647[outside_mask],
            py_32647[outside_mask],
            s=1.4,
            color="#e41a1c",
            alpha=0.55,
            marker="s",
            linewidths=0,
            zorder=2,
        )

    if not parks_gdf.empty:
        parks_gdf.plot(
            ax=ax,
            facecolor="#2ca02c",
            edgecolor="#1b6b1b",
            linewidth=0.35,
            alpha=0.85,
            zorder=3,
        )

    gpd.GeoSeries([prov_geom_32647], crs=TARGET_CRS).boundary.plot(
        ax=ax,
        color="#111111",
        linewidth=1.2,
        zorder=4,
    )

    pad_x = dx * 0.03
    pad_y = dy * 0.03
    ax.set_xlim(minx - pad_x, maxx + pad_x)
    ax.set_ylim(miny - pad_y, maxy + pad_y)
    ax.set_aspect("equal")

    ax.set_title(
        "Bangkok: parks (LDD U601 + OSM) and residents beyond 300 m (WorldPop 2020)",
        fontsize=12,
        pad=10,
    )
    ax.set_xlabel("Easting (m, EPSG:32647)", fontsize=10)
    ax.set_ylabel("Northing (m, EPSG:32647)", fontsize=10)
    ax.grid(True, linestyle="--", linewidth=0.4, alpha=0.4)

    handles = [
        Line2D([0], [0], color="#111111", linewidth=1.4, label="Province boundary"),
        Patch(
            facecolor="#2ca02c",
            edgecolor="#1b6b1b",
            alpha=0.85,
            label="Parks (LDD U601 + OSM, all sizes)",
        ),
        Patch(
            facecolor="#e41a1c",
            alpha=0.55,
            label="WorldPop 2020 (pop > 0) beyond 300 m",
        ),
    ]
    ax.legend(handles=handles, loc="lower right", frameon=True, fontsize=9)

    fig.subplots_adjust(left=0.09, right=0.97, top=0.92, bottom=0.09)
    out_png = os.path.join(out_dir, "c29-map-bangkok.png")
    fig.savefig(out_png, dpi=dpi)
    plt.close(fig)


def main() -> None:
    """Run park accessibility analysis across requested provinces."""
    args = parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    ldd_map = parse_ldd_mapping(args.ldd)

    to_32647 = pyproj.Transformer.from_crs(WGS84_CRS, TARGET_CRS, always_xy=True)
    to_4326 = pyproj.Transformer.from_crs(TARGET_CRS, WGS84_CRS, always_xy=True)

    boundaries_gdf = pyogrio.read_dataframe(args.boundaries)
    if boundaries_gdf.crs is None:
        boundaries_gdf = boundaries_gdf.set_crs(WGS84_CRS)
    elif boundaries_gdf.crs.to_string() != WGS84_CRS:
        boundaries_gdf = boundaries_gdf.to_crs(WGS84_CRS)

    results_rows: list[dict[str, object]] = []
    kml_target = args.kml_province.strip() if args.kml_province else ""

    for province in args.provinces:
        t0 = time.perf_counter()
        print(f"Processing province: {province}")

        prov_4326, prov_32647 = load_province_boundary(boundaries_gdf, province, to_32647)
        px_32647, py_32647, pop_in, pop_total = extract_province_population(
            args.worldpop, prov_4326, to_32647
        )

        osm_polys = load_osm_parks_for_province(args.osm, prov_32647, to_4326)

        source_polys: dict[str, list[Polygon]] = {}
        if province in ldd_map:
            is_kml_prov = bool(kml_target and province == kml_target)
            ldd_gdf = load_ldd_u601(ldd_map[province], need_des_th=is_kml_prov)
            if is_kml_prov:
                write_kml_sample(
                    ldd_gdf=ldd_gdf,
                    province=province,
                    n=args.kml_n,
                    seed=args.kml_seed,
                    out_dir=args.out_dir,
                    to_4326=to_4326,
                )
            ldd_polys = collect_valid_polygons(ldd_gdf.geometry.values)
            source_polys["LDD"] = ldd_polys
            source_polys["OSM"] = osm_polys
            source_polys["LDD+OSM"] = ldd_polys + osm_polys
        else:
            source_polys["OSM"] = osm_polys

        bangkok_map_data: tuple[gpd.GeoDataFrame, np.ndarray] | None = None

        for source, polys in source_polys.items():
            merged_all = merge_parks(polys)
            gpkg_path = os.path.join(args.out_dir, f"parks_{province}_{source}.gpkg")
            merged_all.to_file(gpkg_path, layer="parks", driver="GPKG", engine="pyogrio")

            for min_ha in MIN_HA_THRESHOLDS:
                kept = merged_all[merged_all["area_ha"] >= min_ha]
                parks_count = int(len(kept))
                parks_area_ha = float(kept["area_ha"].sum()) if parks_count > 0 else 0.0

                within_mask = compute_within_mask(kept, px_32647, py_32647)
                pop_within = (
                    float(np.sum(pop_in[within_mask], dtype=np.float64))
                    if len(pop_in) > 0
                    else 0.0
                )
                pct_within = (
                    round((pop_within / pop_total) * 100.0, 1) if pop_total > 0.0 else 0.0
                )

                row = {
                    "province": province,
                    "source": source,
                    "min_ha": min_ha,
                    "parks_count": parks_count,
                    "parks_area_ha": round(parks_area_ha, 4),
                    "population_total": round(pop_total, 2),
                    "population_within": round(pop_within, 2),
                    "pct_within": pct_within,
                }
                results_rows.append(row)
                print(
                    f"  {row['province']}, {row['source']}, min_ha={row['min_ha']}, "
                    f"parks={row['parks_count']}, area_ha={row['parks_area_ha']:.4f}, "
                    f"pop_total={row['population_total']:.2f}, "
                    f"pop_within={row['population_within']:.2f}, "
                    f"pct_within={row['pct_within']:.1f}%"
                )

                if province == args.map_province and source == "LDD+OSM" and min_ha == 0:
                    bangkok_map_data = (kept, within_mask)

        if province == args.map_province and bangkok_map_data is not None:
            kept_bkk, mask_bkk = bangkok_map_data
            write_bangkok_map(
                prov_geom_32647=prov_32647,
                parks_gdf=kept_bkk,
                px_32647=px_32647,
                py_32647=py_32647,
                pop_in=pop_in,
                within_mask=mask_bkk,
                out_dir=args.out_dir,
            )

        elapsed = time.perf_counter() - t0
        print(f"Timing [{province}]: {elapsed:.2f} s")

    results_df = pd.DataFrame(
        results_rows,
        columns=[
            "province",
            "source",
            "min_ha",
            "parks_count",
            "parks_area_ha",
            "population_total",
            "population_within",
            "pct_within",
        ],
    )
    results_csv = os.path.join(args.out_dir, "c29-results.csv")
    results_df.to_csv(results_csv, index=False, encoding="utf-8")


if __name__ == "__main__":
    main()
