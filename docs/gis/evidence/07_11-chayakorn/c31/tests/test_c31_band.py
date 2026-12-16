"""Tests for c31_band.py (synthetic frames, offline)."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import c31_band  # noqa: E402


@pytest.mark.parametrize("pct, expected", [
    (28.99, "below"), (29.0, "inconclusive"), (29.3, "inconclusive"), (30.0, "inconclusive"),
    (30.5, "inconclusive"), (31.0, "inconclusive"), (31.01, "above"), (0.0, "below"), (87.5, "above"),
])
def test_classify_uses_the_same_one_point_band_on_both_sides(pct, expected):
    assert c31_band.classify(pct) == expected


def _frames(rows):
    rec = pd.DataFrame([{"province": p, "ldd_year": 2565, "province_m2": 100.0, "canopy_m2": c} for p, c, *_ in rows])
    bd = pd.DataFrame([{"province": p, "A3_total_m2": a3, "A4_m2": a4} for p, _, a3, a4, _ in rows])
    cs = pd.DataFrame([{"province": p, "A302_pure_m2": rubber} for p, *_, rubber in rows])
    return rec, bd, cs


def test_build_band_skips_provinces_that_start_below_the_target_and_classifies_both_definitions():
    rows = [
        # province, canopy, A3_total, A4, A302_pure  (all on a 100 m2 province, so m2 = %)
        ("start-below", 22.0, 1.0, 0.0, 0.0),
        ("clearly-below", 50.0, 25.0, 0.0, 10.0),   # main 25.0 below · FAO 35.0 above
        ("near-low-edge", 40.0, 11.0, 0.0, 0.0),    # main 29.0 inconclusive (edge) · FAO 29.0 inconclusive
        ("near-high-edge", 40.0, 9.0, 0.0, 9.0),    # main 31.0 inconclusive (edge) · FAO 40.0 above
        ("clearly-above", 80.0, 30.0, 10.0, 20.0),  # main 40.0 above · FAO 60.0 above
        ("removal-exceeds", 31.0, 40.0, 0.0, 0.0),  # clipped at 0 -> below
    ]
    band = c31_band.build_band(*_frames(rows))
    assert list(band["province"]) == ["clearly-below", "near-low-edge", "near-high-edge", "clearly-above", "removal-exceeds"]
    assert list(band["pct_main"]) == [25.0, 29.0, 31.0, 40.0, 0.0]
    assert list(band["band_main"]) == ["below", "inconclusive", "inconclusive", "above", "below"]
    assert list(band["pct_fao"]) == [35.0, 29.0, 40.0, 60.0, 0.0]
    assert list(band["band_fao"]) == ["above", "inconclusive", "above", "above", "below"]
    assert c31_band.counts(band, "band_main") == {"below": 2, "inconclusive": 2, "above": 1}
    assert c31_band.counts(band, "band_fao") == {"below": 1, "inconclusive": 1, "above": 3}


def test_counts_always_has_three_classes():
    band = pd.DataFrame({"band_main": ["above", "above"]})
    assert c31_band.counts(band, "band_main") == {"below": 0, "inconclusive": 0, "above": 2}


def test_committed_csvs_give_the_reported_counts():
    """The numbers written in c31-summary.md must come from the committed CSVs."""
    rec = pd.read_csv(ROOT / "c31-recalc.csv", encoding="utf-8-sig")
    bd = pd.read_csv(ROOT / "c31-ldd-breakdown.csv", encoding="utf-8-sig")
    cs = pd.read_csv(ROOT / "c31-crop-split.csv", encoding="utf-8-sig")
    band = c31_band.build_band(rec, bd, cs)
    assert len(band) == 11
    assert c31_band.counts(band, "band_main") == {"below": 6, "inconclusive": 2, "above": 3}
    assert c31_band.counts(band, "band_fao") == {"below": 0, "inconclusive": 1, "above": 10}
    by = band.set_index("province")
    assert by.loc["Nakhon Si Thammarat", "band_main"] == "inconclusive"
    assert by.loc["Sakon Nakhon", "band_main"] == "inconclusive"
    assert by.loc["Si Sa Ket", "band_fao"] == "inconclusive"
