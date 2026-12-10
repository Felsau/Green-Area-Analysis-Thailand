"""Step 1: Compute ESA WorldCover v200 tree canopy share (500 m) for all 77 provinces in Thailand.

Canopy area logic is copied from canopy.py origin/main (`canopy_main.py`) so that
WorldCover constants, `_fractional_area`, and `fractional_cover` match the system
reference calculation, while computing whole-province area (including water) via
`ee.Image.pixelArea()` at the same 500 m scale.

Note: Console output uses ASCII only (Windows cp874 compatibility).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

# Lazily populated in run() only (real `ee` in live mode, fake `ee` in --dry-run)
ee: Any = None

# ---------------------------------------------------------------------------
# copied from canopy.py origin/main
# ---------------------------------------------------------------------------
WORLDCOVER_ASSET = "ESA/WorldCover/v200"
WORLDCOVER_EPOCH_YEAR = 2021
ESA_TREE_COVER_CLASS = 10
WORLDCOVER_NATIVE_SCALE_M = 10
FRACTION_MAX_PIXELS = 4096


def fractional_cover(mask, native_scale_m: int, name: str):
    """copied from canopy.py origin/main"""
    return (
        mask.reproject(ee.Projection("EPSG:4326").atScale(native_scale_m))
        .reduceResolution(
            reducer=ee.Reducer.mean(),
            bestEffort=True,
            maxPixels=FRACTION_MAX_PIXELS,
        )
        .rename(name)
    )


def _fractional_area(mask, native_scale_m: int, name: str):
    """copied from canopy.py origin/main"""
    return fractional_cover(mask, native_scale_m, name).multiply(
        ee.Image.pixelArea()
    ).rename(name)


def canopy_area_bands(geom):
    """WorldCover v200 class 10 fractional canopy area band (copied from canopy.py origin/main)
    plus whole-province pixelArea band at the same scale."""
    wc_trees = (
        ee.ImageCollection(WORLDCOVER_ASSET)
        .first()
        .eq(ESA_TREE_COVER_CLASS)
        .unmask(0)
    )
    pixel_area = ee.Image.pixelArea()
    return (
        _fractional_area(wc_trees, WORLDCOVER_NATIVE_SCALE_M, "canopy_area")
        .addBands(pixel_area.rename("province_area"))
        .clip(geom)
    )


# ---------------------------------------------------------------------------
# Explicit province matching and reference values
# ---------------------------------------------------------------------------
DEFAULT_GEOJSON = Path(r"<gis-w6-work>\c29\thailand_main.json")
DEFAULT_OUTPUT = Path(r"<gis-w6-work>\c31\c31-canopy-77.csv")
DEFAULT_SCALE_M = 500
FLAG_THRESHOLD_POINTS = 1.0

# Explicit mapping: system reference name -> GeoJSON properties["name"]
REFERENCE_TO_GEOJSON_NAME: dict[str, str] = {
    "Bangkok": "Bangkok Metropolis",
    "Maha Sarakham": "Maha Sarakham",
}

SYSTEM_REFERENCE_PCT: dict[str, float] = {
    "Bangkok": 22.2,
    "Maha Sarakham": 13.1,
}

CSV_COLUMNS = [
    "province",
    "canopy_m2",
    "province_m2",
    "canopy_pct",
    "system_reference_pct",
    "diff_points",
    "flag",
]


def load_province_features(geojson_path: Path) -> list[dict[str, Any]]:
    """Load GeoJSON features and validate explicit province names."""
    with geojson_path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)

    features = data.get("features")
    if not isinstance(features, list) or not features:
        raise ValueError(f"No features found in {geojson_path}")

    seen: set[str] = set()
    duplicates: list[str] = []
    unnamed_indices: list[int] = []
    for idx, feat in enumerate(features):
        props = feat.get("properties") or {}
        name = props.get("name")
        if not isinstance(name, str) or not name.strip():
            unnamed_indices.append(idx)
            continue
        if name in seen:
            duplicates.append(name)
        seen.add(name)

    if unnamed_indices:
        raise ValueError(
            f"Features missing properties['name'] at indices: {unnamed_indices}"
        )
    if duplicates:
        raise ValueError(f"Duplicate province names in GeoJSON: {sorted(duplicates)}")

    return features


def resolve_reference_mapping(
    province_names: list[str],
) -> dict[str, float]:
    """Match explicit system reference names against GeoJSON province names.

    Lists any unmatched reference names and raises ValueError to stop execution.
    """
    available = set(province_names)
    unmatched: list[str] = []
    matched: dict[str, float] = {}

    for ref_name, ref_pct in SYSTEM_REFERENCE_PCT.items():
        geojson_name = REFERENCE_TO_GEOJSON_NAME.get(ref_name)
        if geojson_name is None or geojson_name not in available:
            unmatched.append(
                f"{ref_name} (expected GeoJSON name: {geojson_name!r})"
            )
        else:
            matched[geojson_name] = ref_pct

    if unmatched:
        raise ValueError(
            "Unmatched system reference province names: " + "; ".join(unmatched)
        )

    return matched


def build_fake_ee(dry_run_values: dict[str, tuple[float, float]] | None = None) -> Any:
    """Create a fake `ee` module using unittest.mock for offline --dry-run testing."""
    fake = MagicMock(name="ee")
    fake.Initialize = MagicMock(name="ee.Initialize")

    values = dry_run_values or {}
    default_pair = (350_000_000.0, 1_000_000_000.0)
    bangkok_pair = (222_000_000.0, 1_000_000_000.0)
    maha_pair = (131_000_000.0, 1_000_000_000.0)

    def make_geometry(geojson_geom: dict[str, Any]) -> MagicMock:
        geom_mock = MagicMock(name="ee.Geometry")
        geom_mock._geojson = geojson_geom
        return geom_mock

    fake.Geometry.side_effect = make_geometry

    def make_image_chain(province_hint: str | None = None) -> MagicMock:
        img = MagicMock(name="ee.Image")
        img.first.return_value = img
        img.eq.return_value = img
        img.unmask.return_value = img
        img.reproject.return_value = img
        img.reduceResolution.return_value = img
        img.rename.return_value = img
        img.multiply.return_value = img
        img.addBands.return_value = img

        def _clip(geom_obj: Any) -> MagicMock:
            clipped = MagicMock(name="ee.Image.clipped")
            hint = getattr(geom_obj, "_province_name", province_hint)

            def _reduce_region(**_kwargs: Any) -> MagicMock:
                res = MagicMock(name="ee.Dictionary")
                if hint in values:
                    c_m2, p_m2 = values[hint]
                elif hint == "Bangkok Metropolis":
                    c_m2, p_m2 = bangkok_pair
                elif hint == "Maha Sarakham":
                    c_m2, p_m2 = maha_pair
                else:
                    c_m2, p_m2 = default_pair
                res.getInfo.return_value = {
                    "canopy_area": c_m2,
                    "province_area": p_m2,
                }
                return res

            clipped.reduceRegion.side_effect = _reduce_region
            return clipped

        img.clip.side_effect = _clip
        return img

    fake.ImageCollection.side_effect = lambda *_a, **_kw: make_image_chain()
    fake.Image.pixelArea.side_effect = lambda: make_image_chain()
    return fake


def compute_province_stats(
    feature: dict[str, Any],
    scale_m: int,
    max_retries: int,
    retry_delay_s: float,
) -> tuple[float, float]:
    """Compute (canopy_m2, province_m2) for one province feature with retries."""
    province_name = feature["properties"]["name"]
    geom = ee.Geometry(feature["geometry"])
    # Attach hint only for fake dry-run inspection; real ee ignores Python attributes.
    try:
        setattr(geom, "_province_name", province_name)
    except Exception:
        pass

    last_err: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            image = canopy_area_bands(geom)
            result = image.reduceRegion(
                reducer=ee.Reducer.sum(),
                geometry=geom,
                scale=scale_m,
                maxPixels=1e10,
                bestEffort=False,
            ).getInfo()

            if not result:
                raise RuntimeError(f"Empty reduceRegion result for {province_name}")
            canopy_m2 = result.get("canopy_area")
            province_m2 = result.get("province_area")
            if canopy_m2 is None or province_m2 is None or float(province_m2) <= 0:
                raise RuntimeError(
                    f"Invalid values for {province_name}: {result!r}"
                )
            return float(canopy_m2), float(province_m2)
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            if attempt < max_retries:
                sleep_s = retry_delay_s * (2 ** (attempt - 1))
                print(
                    f"[retry {attempt}/{max_retries}] {province_name}: {exc}; "
                    f"waiting {sleep_s:.1f}s",
                    file=sys.stderr,
                )
                time.sleep(sleep_s)

    raise RuntimeError(
        f"Failed computing {province_name} after {max_retries} attempts: {last_err}"
    ) from last_err


def run_canopy77(
    geojson_path: Path,
    output_path: Path,
    project: str,
    scale_m: int = DEFAULT_SCALE_M,
    max_retries: int = 3,
    retry_delay_s: float = 2.0,
    dry_run: bool = False,
    fake_ee: Any = None,
) -> list[dict[str, Any]]:
    """Run step 1 canopy calculation for all provinces and write CSV."""
    global ee  # noqa: PLW0603

    if not project or not project.strip():
        raise ValueError("--project is required and cannot be empty")

    features = load_province_features(geojson_path)
    province_names = [f["properties"]["name"] for f in features]
    ref_map = resolve_reference_mapping(province_names)

    if dry_run:
        ee = fake_ee if fake_ee is not None else build_fake_ee()
    else:
        import ee as real_ee  # Lazy import only for real runs

        ee = real_ee

    ee.Initialize(project=project)

    rows: list[dict[str, Any]] = []
    for idx, feature in enumerate(features, start=1):
        province = feature["properties"]["name"]
        canopy_m2, province_m2 = compute_province_stats(
            feature=feature,
            scale_m=scale_m,
            max_retries=max_retries,
            retry_delay_s=0.0 if dry_run else retry_delay_s,
        )
        canopy_pct = round((canopy_m2 / province_m2) * 100.0, 1)

        if province in ref_map:
            ref_pct = ref_map[province]
            diff_points = round(canopy_pct - ref_pct, 1)
            flag: bool | str = abs(diff_points) > FLAG_THRESHOLD_POINTS
            ref_val: float | str = ref_pct
            diff_val: float | str = diff_points
        else:
            ref_val = ""
            diff_val = ""
            flag = ""

        rows.append(
            {
                "province": province,
                "canopy_m2": round(canopy_m2, 2),
                "province_m2": round(province_m2, 2),
                "canopy_pct": canopy_pct,
                "system_reference_pct": ref_val,
                "diff_points": diff_val,
                "flag": flag,
            }
        )
        print(f"[{idx}/{len(features)}] {province}: {canopy_pct:.1f}%")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} rows to {output_path}")
    return rows


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compute ESA WorldCover v200 tree canopy share at 500 m for Thai provinces."
    )
    parser.add_argument(
        "--project",
        required=True,
        help="Required Google Earth Engine cloud project ID (no default).",
    )
    parser.add_argument(
        "--geojson",
        type=Path,
        default=DEFAULT_GEOJSON,
        help=f"Province boundaries GeoJSON (default: {DEFAULT_GEOJSON}).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Output CSV path (default: {DEFAULT_OUTPUT}).",
    )
    parser.add_argument(
        "--scale",
        type=int,
        default=DEFAULT_SCALE_M,
        help=f"reduceRegion scale in metres (default: {DEFAULT_SCALE_M}).",
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=3,
        help="Max attempts per province on GEE errors (default: 3).",
    )
    parser.add_argument(
        "--retry-delay",
        type=float,
        default=2.0,
        help="Initial retry delay in seconds (exponential backoff, default: 2.0).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Use a fake ee module (unittest.mock) for offline testing.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        run_canopy77(
            geojson_path=args.geojson,
            output_path=args.output,
            project=args.project,
            scale_m=args.scale,
            max_retries=args.max_retries,
            retry_delay_s=args.retry_delay,
            dry_run=args.dry_run,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
