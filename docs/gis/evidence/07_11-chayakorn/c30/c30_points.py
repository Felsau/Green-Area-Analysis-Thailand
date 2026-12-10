"""Build deduplicated C30 point table with LDD parcel lookup and rule classification."""

from __future__ import annotations

import argparse
import csv
import importlib.util
import re
import zipfile
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
import pyogrio
import pyproj
from shapely.geometry import Point

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_NONTHABURI_ZIP = Path(r"<home>\gis-w4-ldd\ldd-77\นนทบุรี2567.zip")
DEFAULT_BANGKOK_ZIP = Path(r"<home>\gis-w4-ldd\ldd-77\Landuse_Bangkok_2566_.zip")
DEFAULT_BACKEND_RULES = BASE_DIR / "ref" / "ldd_planting_81b64b0.py"
DEFAULT_C23_RULES = BASE_DIR / "ref" / "c23-ldd-rules.csv"

SHAPEFILE_EXTS = {".shp", ".shx", ".dbf", ".prj", ".cpg", ".sbn", ".sbx", ".qix"}
COMPOSITE_SPLIT_RE = re.compile(r"[/+\s]+")
NO_PARCEL = "no_parcel"

OUTPUT_COLUMNS = [
    "point_id",
    "province",
    "levels",
    "district",
    "rank",
    "lat",
    "lon",
    "lu_code",
    "group_backend",
    "group_c23",
    "c23_missing_codes",
]


def _safe_console(value: Any) -> str:
    """Return an ASCII-safe representation for cp874 consoles."""
    return ascii(str(value))


def _province_key(province: str) -> str:
    p = province.strip().lower()
    if "bangkok" in p or p == "bkk":
        return "bangkok"
    if "nonthaburi" in p or p == "nbi":
        return "nonthaburi"
    return re.sub(r"[^a-z0-9]+", "_", p).strip("_") or "province"


def _province_prefix(province: str) -> str:
    key = _province_key(province)
    if key == "bangkok":
        return "BKK"
    if key == "nonthaburi":
        return "NBI"
    chars = re.sub(r"[^A-Z0-9]", "", province.upper())
    return (chars[:3] or "PTS").ljust(3, "X")


def load_classify_code(backend_rules_path: Path):
    """Import classify_code by file path from ref/ldd_planting_81b64b0.py."""
    path = Path(backend_rules_path).resolve()
    spec = importlib.util.spec_from_file_location("ldd_planting_backend", str(path))
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load backend rules module from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, "classify_code"):
        raise AttributeError(f"classify_code not found in {path}")
    return module.classify_code


def load_c23_rules(c23_rules_path: Path) -> dict[str, str]:
    """Load c23-ldd-rules.csv mapping uppercase code -> proposed group."""
    rules: dict[str, str] = {}
    with Path(c23_rules_path).open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            code = (row.get("code") or "").strip().upper()
            proposed = (row.get("proposed") or "").strip().lower()
            if code and proposed:
                rules[code] = proposed
    return rules


def classify_c23_code(
    lu_code: str | None,
    rules_map: dict[str, str],
) -> tuple[str, list[str]]:
    """Classify an LDD LU_CODE using c23 proposed rules and composite splitting.

    Splits on '/', '+', or whitespace. Missing parts count as 'neutral' and are
    returned in order of appearance (deduplicated). Empty lu_code -> ('no_parcel', []).
    """
    if lu_code is None or not str(lu_code).strip():
        return NO_PARCEL, []

    parts = [p.strip().upper() for p in COMPOSITE_SPLIT_RE.split(str(lu_code).strip()) if p.strip()]
    if not parts:
        return NO_PARCEL, []

    statuses: set[str] = set()
    missing: list[str] = []
    seen_missing: set[str] = set()

    for part in parts:
        group = rules_map.get(part)
        if group is None:
            statuses.add("neutral")
            if part not in seen_missing:
                seen_missing.add(part)
                missing.append(part)
        else:
            statuses.add(group)

    if "exclude" in statuses:
        return "exclude", missing
    if "prefer" in statuses:
        return "prefer", missing
    return "neutral", missing


def parse_recommend_csv(csv_path: Path) -> list[dict[str, Any]]:
    """Parse one exportRecommendCsv file, keeping only the top_locations table."""
    with Path(csv_path).open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))

    if not rows:
        return []

    header_row = rows[0]
    if len(header_row) < 2 or header_row[0].strip() != "Planting recommendation":
        raise ValueError(f"Unexpected header row in {csv_path}: {_safe_console(header_row[:3])}")

    province = header_row[1].strip()
    district = header_row[2].strip() if len(header_row) > 2 else ""
    level = "district" if district else "province"

    table_start = None
    for idx, row in enumerate(rows[1:], start=1):
        if (
            len(row) >= 3
            and row[1].strip().lower() == "latitude"
            and row[2].strip().lower() == "longitude"
        ):
            table_start = idx + 1
            break

    if table_start is None:
        return []

    parsed: list[dict[str, Any]] = []
    for row in rows[table_start:]:
        if not row or not any(cell.strip() for cell in row):
            break
        if len(row) < 3:
            break
        try:
            rank = int(float(row[0].strip()))
            lat = float(row[1].strip())
            lon = float(row[2].strip())
        except ValueError:
            break
        parsed.append(
            {
                "province": province,
                "level": level,
                "district": district,
                "rank": rank,
                "lat": lat,
                "lon": lon,
            }
        )
    return parsed


def read_and_dedup_exports(export_dir: Path) -> list[dict[str, Any]]:
    """Read all CSVs in export_dir and deduplicate points by (province, lat6, lon6)."""
    csv_files = sorted(Path(export_dir).glob("*.csv"))
    raw_rows: list[dict[str, Any]] = []
    for csv_path in csv_files:
        raw_rows.extend(parse_recommend_csv(csv_path))

    # Process province-level rows before district-level rows so rank/order is deterministic.
    raw_rows.sort(
        key=lambda r: (
            _province_prefix(r["province"]),
            r["province"],
            0 if r["level"] == "province" else 1,
            r["district"],
            r["rank"],
            round(r["lat"], 6),
            round(r["lon"], 6),
        )
    )

    merged: dict[tuple[str, float, float], dict[str, Any]] = {}
    for row in raw_rows:
        key = (row["province"], round(row["lat"], 6), round(row["lon"], 6))
        if key not in merged:
            merged[key] = {
                "province": row["province"],
                "_levels": [row["level"]],
                "_districts": [row["district"]] if row["district"] else [],
                "rank": row["rank"],
                "lat": row["lat"],
                "lon": row["lon"],
            }
        else:
            entry = merged[key]
            if row["level"] not in entry["_levels"]:
                entry["_levels"].append(row["level"])
            if row["district"] and row["district"] not in entry["_districts"]:
                entry["_districts"].append(row["district"])

    points = list(merged.values())
    points.sort(
        key=lambda r: (
            _province_prefix(r["province"]),
            r["province"],
            0 if "province" in r["_levels"] else 1,
            r["rank"],
            round(r["lat"], 6),
            round(r["lon"], 6),
        )
    )

    counters: dict[str, int] = {}
    for pt in points:
        prefix = _province_prefix(pt["province"])
        counters[prefix] = counters.get(prefix, 0) + 1
        pt["point_id"] = f"{prefix}-{counters[prefix]:04d}"
        ordered_levels = [lv for lv in ("province", "district") if lv in pt["_levels"]]
        pt["levels"] = ";".join(ordered_levels)
        pt["district"] = ";".join(pt["_districts"])
        del pt["_levels"]
        del pt["_districts"]

    return points


def _decode_zip_member_name(info: zipfile.ZipInfo) -> str:
    """Decode ZipInfo filename handling legacy cp874 entries without UTF-8 flag."""
    if info.flag_bits & 0x800:
        return info.filename
    raw = info.filename.encode("cp437")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp874", errors="replace")


def _select_shp_member(
    zf: zipfile.ZipFile,
    layer_override: str | None = None,
) -> tuple[zipfile.ZipInfo, str]:
    """Inspect a zip archive and choose the land use .shp member."""
    shp_candidates: list[tuple[zipfile.ZipInfo, str]] = []
    for info in zf.infolist():
        if info.is_dir():
            continue
        decoded = _decode_zip_member_name(info)
        if decoded.lower().endswith(".shp"):
            shp_candidates.append((info, decoded))

    if not shp_candidates:
        raise FileNotFoundError("No .shp member found in LDD zip archive.")

    if layer_override:
        target = layer_override.strip().lower()
        for info, decoded in shp_candidates:
            stem_dec = Path(decoded).stem.lower()
            stem_raw = Path(info.filename).stem.lower()
            if target in (stem_dec, stem_raw, decoded.lower(), info.filename.lower()):
                return info, decoded
        raise ValueError(f"Requested layer {_safe_console(layer_override)} not found in zip.")

    if len(shp_candidates) == 1:
        return shp_candidates[0]

    for info, decoded in shp_candidates:
        name_lower = Path(decoded).stem.lower()
        if name_lower == "lu" or any(
            tok in name_lower for tok in ("landuse", "land_use", "lu_", "_lu", "ldd")
        ):
            return info, decoded

    return shp_candidates[0]


def _detect_code_field(fields: list[str], code_field_override: str | None = None) -> str:
    """Find the LU_CODE field name by inspection or override."""
    if code_field_override:
        for fld in fields:
            if fld.lower() == code_field_override.strip().lower():
                return fld
        raise ValueError(
            f"Code field {_safe_console(code_field_override)} not in fields: {fields}"
        )

    preferred = ("lu_code", "lucode", "lu_cd", "landuse_cd", "code")
    lower_map = {fld.lower(): fld for fld in fields}
    for cand in preferred:
        if cand in lower_map:
            return lower_map[cand]

    for fld in fields:
        fl = fld.lower()
        if "lu" in fl and "code" in fl:
            return fld
    for fld in fields:
        if "code" in fld.lower():
            return fld

    raise ValueError(f"Could not detect LU_CODE field from shapefile fields: {fields}")


def _extract_shapefile_members(
    zf: zipfile.ZipFile,
    shp_info: zipfile.ZipInfo,
    shp_decoded: str,
    target_dir: Path,
) -> Path:
    """Extract only the shapefile sidecar members into target_dir (read-only on zip)."""
    if target_dir.exists():
        for existing in target_dir.iterdir():
            if existing.is_file():
                existing.unlink()
    else:
        target_dir.mkdir(parents=True, exist_ok=True)
    shp_parent_raw = str(Path(shp_info.filename).parent).replace("\\", "/")
    shp_stem_raw = Path(shp_info.filename).stem.lower()
    shp_stem_dec = Path(shp_decoded).stem

    extracted_shp: Path | None = None
    for info in zf.infolist():
        if info.is_dir():
            continue
        parent_raw = str(Path(info.filename).parent).replace("\\", "/")
        ext = Path(info.filename).suffix.lower()
        if parent_raw != shp_parent_raw or ext not in SHAPEFILE_EXTS:
            continue
        if Path(info.filename).stem.lower() != shp_stem_raw:
            continue

        out_path = target_dir / f"{shp_stem_dec}{ext}"
        with zf.open(info, "r") as src, out_path.open("wb") as dst:
            dst.write(src.read())
        if ext == ".shp":
            extracted_shp = out_path

    if extracted_shp is None or not extracted_shp.exists():
        raise FileNotFoundError("Failed to extract .shp member from zip archive.")
    return extracted_shp


def _read_prj_crs_from_zip(zf: zipfile.ZipFile, shp_info: zipfile.ZipInfo) -> Any:
    """Read the .prj text from zip for the selected shapefile, if present."""
    shp_parent_raw = str(Path(shp_info.filename).parent).replace("\\", "/")
    shp_stem_raw = Path(shp_info.filename).stem.lower()
    for info in zf.infolist():
        if info.is_dir():
            continue
        parent_raw = str(Path(info.filename).parent).replace("\\", "/")
        if (
            parent_raw == shp_parent_raw
            and Path(info.filename).stem.lower() == shp_stem_raw
            and Path(info.filename).suffix.lower() == ".prj"
        ):
            prj_text = zf.read(info).decode("utf-8", errors="replace").strip()
            if prj_text:
                return pyproj.CRS.from_user_input(prj_text)
    return None


def _read_polys_for_points(
    source: str,
    code_field: str,
    layer_crs: Any,
    points: list[dict[str, Any]],
) -> tuple[gpd.GeoDataFrame, list[float], list[float]]:
    """Transform points to layer_crs and read intersecting parcel bounding box."""
    transformer = pyproj.Transformer.from_crs("EPSG:4326", layer_crs, always_xy=True)
    xs: list[float] = []
    ys: list[float] = []
    for pt in points:
        x, y = transformer.transform(pt["lon"], pt["lat"])
        xs.append(x)
        ys.append(y)

    bbox = (min(xs) - 1.0, min(ys) - 1.0, max(xs) + 1.0, max(ys) + 1.0)
    polys = pyogrio.read_dataframe(source, columns=[code_field], bbox=bbox)
    if polys.crs is None:
        polys = polys.set_crs(layer_crs)
    return polys, xs, ys


def lookup_ldd_codes(
    points: list[dict[str, Any]],
    zip_path: Path,
    province_slug: str,
    ldd_dir: Path,
    layer_override: str | None = None,
    code_field_override: str | None = None,
) -> dict[int, str]:
    """Look up LU_CODE for a list of WGS84 point dicts against an LDD zip."""
    if not points:
        return {}

    zip_path = Path(zip_path).resolve()
    polys = None
    xs: list[float] = []
    ys: list[float] = []
    code_field = ""

    with zipfile.ZipFile(zip_path, "r") as zf:
        shp_info, shp_decoded = _select_shp_member(zf, layer_override=layer_override)
        member_posix = shp_info.filename.replace("\\", "/").lstrip("/")
        vsi_path = f"/vsizip/{zip_path.as_posix()}/{member_posix}"
        prj_crs = _read_prj_crs_from_zip(zf, shp_info)

        try:
            info = pyogrio.read_info(vsi_path)
            fields = list(info.get("fields", []))
            code_field = _detect_code_field(fields, code_field_override=code_field_override)
            crs = info.get("crs") or prj_crs
            if crs is None:
                raise RuntimeError("Missing CRS in /vsizip/ shapefile.")
            polys, xs, ys = _read_polys_for_points(vsi_path, code_field, crs, points)
        except Exception:
            extract_dir = Path(ldd_dir) / province_slug
            local_shp = _extract_shapefile_members(zf, shp_info, shp_decoded, extract_dir)
            info = pyogrio.read_info(str(local_shp))
            fields = list(info.get("fields", []))
            code_field = _detect_code_field(fields, code_field_override=code_field_override)
            crs = info.get("crs")
            if crs is None:
                prj_file = local_shp.with_suffix(".prj")
                if prj_file.exists():
                    crs = pyproj.CRS.from_user_input(
                        prj_file.read_text(encoding="utf-8", errors="replace")
                    )
            if crs is None:
                raise RuntimeError(f"Missing CRS (.prj) for extracted shapefile: {local_shp}")
            polys, xs, ys = _read_polys_for_points(str(local_shp), code_field, crs, points)

    if polys is None or polys.empty:
        return {}

    pts_gdf = gpd.GeoDataFrame(
        {"_pt_idx": list(range(len(points)))},
        geometry=[Point(x, y) for x, y in zip(xs, ys)],
        crs=polys.crs,
    )
    joined = gpd.sjoin(pts_gdf, polys[[code_field, "geometry"]], how="left", predicate="intersects")

    result: dict[int, str] = {}
    for _, row in joined.iterrows():
        idx = int(row["_pt_idx"])
        val = row.get(code_field)
        if pd.isna(val):
            continue
        code_str = str(val).strip()
        if code_str and idx not in result:
            result[idx] = code_str

    return result


def build_c30_points(
    export_dir: Path,
    out_csv: Path,
    nonthaburi_zip: Path = DEFAULT_NONTHABURI_ZIP,
    bangkok_zip: Path = DEFAULT_BANGKOK_ZIP,
    layer: str | None = None,
    code_field: str | None = None,
    backend_rules_path: Path = DEFAULT_BACKEND_RULES,
    c23_rules_path: Path = DEFAULT_C23_RULES,
    ldd_dir: Path | None = None,
) -> pd.DataFrame:
    """Process export CSVs, deduplicate, look up LDD parcels, classify, and write CSV."""
    export_dir = Path(export_dir)
    out_csv = Path(out_csv)
    ldd_root = Path(ldd_dir) if ldd_dir is not None else out_csv.parent / "ldd"

    classify_backend = load_classify_code(backend_rules_path)
    c23_rules = load_c23_rules(c23_rules_path)

    points = read_and_dedup_exports(export_dir)
    if not points:
        df_empty = pd.DataFrame(columns=OUTPUT_COLUMNS)
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        df_empty.to_csv(out_csv, index=False, encoding="utf-8-sig")
        return df_empty

    zip_map = {
        "nonthaburi": Path(nonthaburi_zip),
        "bangkok": Path(bangkok_zip),
    }

    by_prov: dict[str, list[tuple[int, dict[str, Any]]]] = {}
    for global_idx, pt in enumerate(points):
        pkey = _province_key(pt["province"])
        by_prov.setdefault(pkey, []).append((global_idx, pt))

    lu_codes_by_global: dict[int, str] = {}
    for pkey, indexed_pts in by_prov.items():
        if pkey not in zip_map:
            raise ValueError(f"No LDD zip configured for province key: {_safe_console(pkey)}")
        sub_pts = [pt for _, pt in indexed_pts]
        hits = lookup_ldd_codes(
            points=sub_pts,
            zip_path=zip_map[pkey],
            province_slug=pkey,
            ldd_dir=ldd_root,
            layer_override=layer,
            code_field_override=code_field,
        )
        for local_idx, (global_idx, _) in enumerate(indexed_pts):
            if local_idx in hits:
                lu_codes_by_global[global_idx] = hits[local_idx]

    records: list[dict[str, Any]] = []
    for global_idx, pt in enumerate(points):
        lu_code = lu_codes_by_global.get(global_idx, "")
        if not lu_code:
            group_backend = NO_PARCEL
            group_c23 = NO_PARCEL
            missing_codes_str = ""
        else:
            group_backend = classify_backend(lu_code)
            group_c23, missing_list = classify_c23_code(lu_code, c23_rules)
            missing_codes_str = ";".join(missing_list)

        records.append(
            {
                "point_id": pt["point_id"],
                "province": pt["province"],
                "levels": pt["levels"],
                "district": pt["district"],
                "rank": pt["rank"],
                "lat": pt["lat"],
                "lon": pt["lon"],
                "lu_code": lu_code,
                "group_backend": group_backend,
                "group_c23": group_c23,
                "c23_missing_codes": missing_codes_str,
            }
        )

    df = pd.DataFrame(records, columns=OUTPUT_COLUMNS)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_csv, index=False, encoding="utf-8-sig")
    return df


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build C30 deduplicated points with LDD lookup.")
    parser.add_argument("--export-dir", type=Path, default=BASE_DIR / "export")
    parser.add_argument("--out", type=Path, default=BASE_DIR / "c30-points.csv")
    parser.add_argument("--nonthaburi-zip", type=Path, default=DEFAULT_NONTHABURI_ZIP)
    parser.add_argument("--bangkok-zip", type=Path, default=DEFAULT_BANGKOK_ZIP)
    parser.add_argument("--layer", type=str, default=None)
    parser.add_argument("--code-field", type=str, default=None)
    parser.add_argument("--backend-rules", type=Path, default=DEFAULT_BACKEND_RULES)
    parser.add_argument("--c23-rules", type=Path, default=DEFAULT_C23_RULES)
    parser.add_argument("--ldd-dir", type=Path, default=BASE_DIR / "ldd")
    args = parser.parse_args(argv)

    df = build_c30_points(
        export_dir=args.export_dir,
        out_csv=args.out,
        nonthaburi_zip=args.nonthaburi_zip,
        bangkok_zip=args.bangkok_zip,
        layer=args.layer,
        code_field=args.code_field,
        backend_rules_path=args.backend_rules,
        c23_rules_path=args.c23_rules,
        ldd_dir=args.ldd_dir,
    )
    print(f"Wrote {len(df)} points to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
