"""Synthetic unit and integration tests for C31 scripts (offline, no GEE)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import c31_canopy77  # noqa: E402
import c31_ldd_breakdown  # noqa: E402
import c31_recalc  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers for synthetic 50x50 EPSG:32647 raster + parcels
# ---------------------------------------------------------------------------
def _build_synthetic_raster_and_parcels(
    tmp_path: Path, reproject_parcels_to_4326: bool = True
) -> tuple[Path, Path, dict[str, int]]:
    """Create a 50x50 (10 m, EPSG:32647) WorldCover-like raster and LDD parcels.

    50 columns are partitioned into 10 strips of 5 columns (50 m wide each):
      strip 0 (cols  0.. 4): F101        -> 50 tree px -> F
      strip 1 (cols  5.. 9): F501        -> 40 tree px -> F5
      strip 2 (cols 10..14): F601        -> 30 tree px -> F6
      strip 3 (cols 15..19): A302        -> 60 tree px -> A3_other (+ A3_total)
      strip 4 (cols 20..24): A311        -> 70 tree px -> A311 (+ A3_total)
      strip 5 (cols 25..29): A401        -> 25 tree px -> A4
      strip 6 (cols 30..34): A101/U201   -> 20 tree px -> mixed
      strip 7 (cols 35..39): U601        -> 15 tree px -> U
      strip 8 (cols 40..44): A311/A302   -> 35 tree px -> A3_mixed_A311 (+ A3_total)
      strip 9 (cols 45..49):
        rows  0..19: A101                -> 10 tree px -> other
        rows 20..49: uncovered           -> 25 tree px -> no_parcel

    Documented behavior for A311/A302:
    Both tokens fall into main category A3, so it is NOT classified as `mixed`;
    it is shown as `A3_mixed_A311` (separate from pure `A311` and from `A3_other`)
    and counts into `A3_total`, which c31_recalc.py removes.
    """
    width, height = 50, 50
    x0, y0 = 500000.0, 1500000.0
    res = 10.0
    transform = from_origin(x0, y0, res, res)

    # Default non-tree class (e.g. 40 = cropland) across all 50x50 pixels
    arr = np.full((height, width), 40, dtype=np.uint8)

    strips = [
        ("F101", 0, 5, 0, 50, 10),         # 5 * 10 = 50 px
        ("F501", 5, 10, 0, 50, 8),         # 5 * 8 = 40 px
        ("F601", 10, 15, 0, 50, 6),        # 5 * 6 = 30 px
        ("A302", 15, 20, 0, 50, 12),       # 5 * 12 = 60 px
        ("A311", 20, 25, 0, 50, 14),       # 5 * 14 = 70 px
        ("A401", 25, 30, 0, 50, 5),        # 5 * 5 = 25 px
        ("A101/U201", 30, 35, 0, 50, 4),   # 5 * 4 = 20 px
        ("U601", 35, 40, 0, 50, 3),        # 5 * 3 = 15 px
        ("A311/A302", 40, 45, 0, 50, 7),   # 5 * 7 = 35 px
    ]

    parcel_records = []
    for lu_code, c0, c1, r0, r1, tree_rows in strips:
        arr[r0 : r0 + tree_rows, c0:c1] = 10
        geom = box(
            x0 + c0 * res,
            y0 - r1 * res,
            x0 + c1 * res,
            y0 - r0 * res,
        )
        parcel_records.append({"LU_CODE": lu_code, "geometry": geom})

    # Strip 9 top (rows 0..19): A101 -> 10 tree pixels
    arr[0:2, 45:50] = 10
    parcel_records.append(
        {
            "LU_CODE": "A101",
            "geometry": box(x0 + 45 * res, y0 - 20 * res, x0 + 50 * res, y0),
        }
    )
    # Strip 9 bottom (rows 20..49): uncovered -> 25 tree pixels
    arr[20:25, 45:50] = 10

    raster_path = tmp_path / "wc_synth.tif"
    with rasterio.open(
        raster_path,
        "w",
        driver="GTiff",
        height=height,
        width=width,
        count=1,
        dtype=np.uint8,
        crs="EPSG:32647",
        transform=transform,
    ) as dst:
        dst.write(arr, 1)

    gdf = gpd.GeoDataFrame(parcel_records, crs="EPSG:32647")
    if reproject_parcels_to_4326:
        gdf = gdf.to_crs("EPSG:4326")

    parcel_path = tmp_path / "ldd_parcels.gpkg"
    gdf.to_file(parcel_path, driver="GPKG")

    expected_counts = {
        "F": 50,
        "F5": 40,
        "F6": 30,
        "A3_other": 60,  # A302
        "A3_mixed_A311": 35,  # A311/A302
        "A311": 70,
        "A3_total": 60 + 70 + 35,
        "A4": 25,
        "U": 15,
        "other": 10,
        "mixed": 20,
        "no_parcel": 25,
    }
    return raster_path, parcel_path, expected_counts


# ---------------------------------------------------------------------------
# Unit tests: LU_CODE classification
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("F101", "F"),
        ("F501", "F5"),
        ("F601", "F6"),
        ("A300", "A3_other"),
        ("A302", "A3_other"),
        ("A311", "A311"),
        ("A400", "A4"),
        ("A401", "A4"),
        ("U601", "U"),
        ("A101", "other"),
        ("A101/U201", "mixed"),
        ("A101+U201", "mixed"),
        ("A101 U201", "mixed"),
        ("F101/F201", "F"),
        ("A311/A302", "A3_mixed_A311"),
        ("A302/A300", "A3_other"),
        ("A311/A311", "A311"),
    ],
)
def test_classify_lu_code(code: str, expected: str) -> None:
    assert c31_ldd_breakdown.classify_lu_code(code) == expected


# ---------------------------------------------------------------------------
# Integration test: Step 2 LDD overlay on synthetic 50x50 raster
# ---------------------------------------------------------------------------
def test_ldd_breakdown_synthetic(tmp_path: Path) -> None:
    raster_path, parcel_path, expected = _build_synthetic_raster_and_parcels(
        tmp_path, reproject_parcels_to_4326=True
    )
    csv_path = tmp_path / "c31-ldd-breakdown.csv"

    row = c31_ldd_breakdown.compute_ldd_breakdown(
        province="Test Province",
        raster_path=raster_path,
        ldd_path=parcel_path,
        ldd_year=2021,
        lu_field="LU_CODE",
    )
    c31_ldd_breakdown.upsert_breakdown_csv(csv_path, row)

    total_expected = sum(
        expected[k]
        for k in ["F", "F5", "F6", "A3_total", "A4", "U", "other", "mixed", "no_parcel"]
    )
    assert total_expected == 380
    assert row["total_tree_pixels"] == total_expected
    assert row["total_tree_m2"] == pytest.approx(total_expected * 100.0)
    assert row["ldd_year"] == 2021

    for cat, exp_px in expected.items():
        assert row[f"{cat}_pixels"] == exp_px, f"Mismatch for {cat}_pixels"
        assert row[f"{cat}_m2"] == pytest.approx(exp_px * 100.0)
        assert row[f"{cat}_pct"] == pytest.approx(
            round((exp_px / total_expected) * 100.0, 2)
        )

    # Check A3 identity
    assert row["A3_total_pixels"] == row["A3_other_pixels"] + row["A3_mixed_A311_pixels"] + row["A311_pixels"]

    # Upsert another province and re-update Test Province (keyed by province)
    row2 = dict(row, province="Second Province", ldd_year=2022)
    c31_ldd_breakdown.upsert_breakdown_csv(csv_path, row2)
    row_updated = dict(row, ldd_year=2023)
    df = c31_ldd_breakdown.upsert_breakdown_csv(csv_path, row_updated)
    assert len(df) == 2
    assert int(df.loc[df["province"] == "Test Province", "ldd_year"].iloc[0]) == 2023


# ---------------------------------------------------------------------------
# Step 3 test: recalc arithmetic and 30% crossing flags
# ---------------------------------------------------------------------------
def test_recalc_arithmetic_and_crossing_flags(tmp_path: Path) -> None:
    canopy_csv = tmp_path / "c31-canopy-77.csv"
    breakdown_csv = tmp_path / "c31-ldd-breakdown.csv"
    recalc_csv = tmp_path / "c31-recalc.csv"

    # Province A: 35.0% -> main removes 10% -> 25.0% (crosses 30 in main & second)
    # Province B: 40.0% -> main removes 8% -> 32.0%; second removes +7% -> 25.0%
    # Province C: 25.0% -> already below 30% -> crosses_30 must be False
    pd.DataFrame(
        [
            {
                "province": "ProvA",
                "canopy_m2": 350_000.0,
                "province_m2": 1_000_000.0,
                "canopy_pct": 35.0,
                "system_reference_pct": "",
                "diff_points": "",
                "flag": "",
            },
            {
                "province": "ProvB",
                "canopy_m2": 400_000.0,
                "province_m2": 1_000_000.0,
                "canopy_pct": 40.0,
                "system_reference_pct": "",
                "diff_points": "",
                "flag": "",
            },
            {
                "province": "ProvC",
                "canopy_m2": 250_000.0,
                "province_m2": 1_000_000.0,
                "canopy_pct": 25.0,
                "system_reference_pct": "",
                "diff_points": "",
                "flag": "",
            },
        ]
    ).to_csv(canopy_csv, index=False, encoding="utf-8-sig")

    pd.DataFrame(
        [
            {
                "province": "ProvA",
                "ldd_year": 2021,
                "A3_total_m2": 70_000.0,
                "A4_m2": 30_000.0,
                "F5_m2": 20_000.0,
                "F6_m2": 10_000.0,
            },
            {
                "province": "ProvB",
                "ldd_year": 2021,
                "A3_total_m2": 60_000.0,
                "A4_m2": 20_000.0,
                "F5_m2": 50_000.0,
                "F6_m2": 20_000.0,
            },
            {
                "province": "ProvC",
                "ldd_year": 2021,
                "A3_total_m2": 50_000.0,
                "A4_m2": 10_000.0,
                "F5_m2": 10_000.0,
                "F6_m2": 10_000.0,
            },
        ]
    ).to_csv(breakdown_csv, index=False, encoding="utf-8-sig")

    out = c31_recalc.recalculate(canopy_csv, breakdown_csv, recalc_csv).set_index(
        "province"
    )

    assert out.loc["ProvA", "pct_main"] == pytest.approx(25.0)
    assert out.loc["ProvA", "pct_second"] == pytest.approx(22.0)
    assert bool(out.loc["ProvA", "crosses_30_main"]) is True
    assert bool(out.loc["ProvA", "crosses_30_second"]) is True
    assert bool(out.loc["ProvA", "crosses_30"]) is True

    assert out.loc["ProvB", "pct_main"] == pytest.approx(32.0)
    assert out.loc["ProvB", "pct_second"] == pytest.approx(25.0)
    assert bool(out.loc["ProvB", "crosses_30_main"]) is False
    assert bool(out.loc["ProvB", "crosses_30_second"]) is True
    assert bool(out.loc["ProvB", "crosses_30"]) is True

    assert out.loc["ProvC", "pct_main"] == pytest.approx(19.0)
    assert out.loc["ProvC", "pct_second"] == pytest.approx(17.0)
    assert bool(out.loc["ProvC", "crosses_30_main"]) is False
    assert bool(out.loc["ProvC", "crosses_30_second"]) is False
    assert bool(out.loc["ProvC", "crosses_30"]) is False


def test_recalc_unmatched_province_stops(tmp_path: Path) -> None:
    canopy_csv = tmp_path / "canopy.csv"
    breakdown_csv = tmp_path / "breakdown.csv"
    pd.DataFrame(
        [
            {
                "province": "Bangkok Metropolis",
                "canopy_m2": 222.0,
                "province_m2": 1000.0,
                "canopy_pct": 22.2,
            }
        ]
    ).to_csv(canopy_csv, index=False)
    pd.DataFrame(
        [
            {
                "province": "Unknown Province",
                "ldd_year": 2021,
                "A3_total_m2": 10.0,
                "A4_m2": 0.0,
                "F5_m2": 0.0,
                "F6_m2": 0.0,
            }
        ]
    ).to_csv(breakdown_csv, index=False)

    with pytest.raises(ValueError, match="Unknown Province"):
        c31_recalc.recalculate(canopy_csv, breakdown_csv, tmp_path / "out.csv")


# ---------------------------------------------------------------------------
# Step 1 test: canopy77 --dry-run with fake ee (unittest.mock)
# ---------------------------------------------------------------------------
def test_canopy77_dry_run_with_fake_ee(tmp_path: Path) -> None:
    geojson_path = tmp_path / "provinces.geojson"
    out_csv = tmp_path / "c31-canopy-77.csv"

    poly = {
        "type": "Polygon",
        "coordinates": [[[100.0, 13.0], [100.1, 13.0], [100.1, 13.1], [100.0, 13.1], [100.0, 13.0]]],
    }
    geojson = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {"name": "Bangkok Metropolis"}, "geometry": poly},
            {"type": "Feature", "properties": {"name": "Maha Sarakham"}, "geometry": poly},
            {"type": "Feature", "properties": {"name": "Chiang Mai"}, "geometry": poly},
        ],
    }
    geojson_path.write_text(json.dumps(geojson), encoding="utf-8")

    # Configure fake ee values: Bangkok differs by 2.0 points -> flag True;
    # Maha Sarakham matches 13.1 -> flag False; Chiang Mai has no reference.
    fake_ee = c31_canopy77.build_fake_ee(
        dry_run_values={
            "Bangkok Metropolis": (242_000_000.0, 1_000_000_000.0),  # 24.2 vs 22.2 -> flag True
            "Maha Sarakham": (131_000_000.0, 1_000_000_000.0),       # 13.1 vs 13.1 -> flag False
            "Chiang Mai": (600_000_000.0, 1_000_000_000.0),          # 60.0 -> no ref
        }
    )

    rc = c31_canopy77.main(
        [
            "--project",
            "dry-run-project",
            "--geojson",
            str(geojson_path),
            "--output",
            str(out_csv),
            "--dry-run",
        ]
    )
    assert rc == 0

    # Also verify fake_ee.Initialize(project=...) with custom mock
    c31_canopy77.run_canopy77(
        geojson_path=geojson_path,
        output_path=out_csv,
        project="custom-proj-id",
        dry_run=True,
        fake_ee=fake_ee,
    )
    fake_ee.Initialize.assert_called_with(project="custom-proj-id")

    df = pd.read_csv(out_csv, encoding="utf-8-sig").set_index("province")
    assert df.loc["Bangkok Metropolis", "canopy_pct"] == pytest.approx(24.2)
    assert df.loc["Bangkok Metropolis", "system_reference_pct"] == pytest.approx(22.2)
    assert df.loc["Bangkok Metropolis", "diff_points"] == pytest.approx(2.0)
    assert bool(df.loc["Bangkok Metropolis", "flag"]) is True

    assert df.loc["Maha Sarakham", "canopy_pct"] == pytest.approx(13.1)
    assert df.loc["Maha Sarakham", "diff_points"] == pytest.approx(0.0)
    assert bool(df.loc["Maha Sarakham", "flag"]) is False

    assert pd.isna(df.loc["Chiang Mai", "system_reference_pct"])


def test_canopy77_unmatched_reference_stops(tmp_path: Path) -> None:
    geojson_path = tmp_path / "incomplete.geojson"
    poly = {
        "type": "Polygon",
        "coordinates": [[[100.0, 13.0], [100.1, 13.0], [100.1, 13.1], [100.0, 13.1], [100.0, 13.0]]],
    }
    geojson = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {"name": "Chiang Mai"}, "geometry": poly},
        ],
    }
    geojson_path.write_text(json.dumps(geojson), encoding="utf-8")

    with pytest.raises(ValueError, match="Unmatched system reference province names"):
        c31_canopy77.run_canopy77(
            geojson_path=geojson_path,
            output_path=tmp_path / "out.csv",
            project="dry-run-project",
            dry_run=True,
            fake_ee=MagicMock(),
        )
