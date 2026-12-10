"""Synthetic tests for c30_summarize.build_points_table (one row per point)."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from c30_summarize import BASE_COLUMNS, build_points_table, mdy_to_iso, parse_export_scores  # noqa: E402


def _export(path: Path, province: str, district: str, rows: list[tuple]) -> None:
    lines = [f"Planting recommendation,{province},{district}", "น้ำหนัก NDVI,0.35", "",
             "Top Locations", "อันดับ,Latitude,Longitude,Score"]
    lines += [f"{r},{lat},{lon},{s}" for r, lat, lon, s in rows]
    lines += ["", "พันธุ์ไม้แนะนำ,ภาคกลาง", "ชื่อไทย,Scientific", "จามจุรี,Samanea saman"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")


def _csv(path: Path, header: list[str], rows: list[list]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


@pytest.fixture()
def case(tmp_path: Path) -> dict:
    exp = tmp_path / "export"
    exp.mkdir()
    _export(exp / "P.csv", "Nonthaburi", "", [(1, 13.9, 100.5, 0.78), (2, 14.0, 100.3, 0.65)])
    _export(exp / "P-D.csv", "Nonthaburi", "บางใหญ่", [(1, 13.9, 100.5, 0.61), (2, 13.8, 100.4, 0.55)])
    _export(exp / "P-Z.csv", "Nonthaburi", "ไทรน้อย", [])
    pts = tmp_path / "points.csv"
    _csv(pts, BASE_COLUMNS, [
        ["NBI-0001", "Nonthaburi", "province;district", "บางใหญ่", 1, 13.9, 100.5, "U401", "exclude", "exclude", ""],
        ["NBI-0002", "Nonthaburi", "province", "บางบัวทอง", 2, 14.0, 100.3, "U201", "neutral", "neutral", ""],
        ["NBI-0003", "Nonthaburi", "district", "บางใหญ่", 2, 13.8, 100.4, "M405", "prefer", "neutral", ""],
    ])
    key = tmp_path / "key.csv"
    _csv(key, ["judge_id", "point_id", "province", "levels", "district", "rank", "lat", "lon",
               "lu_code", "group_backend", "group_c23", "c23_missing_codes"], [
        ["J-0001", "NBI-0003", "Nonthaburi", "district", "บางใหญ่", 2, 13.8, 100.4, "M405", "prefer", "neutral", ""],
        ["J-0002", "NBI-0001", "Nonthaburi", "province;district", "บางใหญ่", 1, 13.9, 100.5, "U401", "exclude", "exclude", ""],
    ])
    judge = tmp_path / "judge.csv"
    _csv(judge, ["judge_id", "point_id", "lat", "lon", "plantable", "image_date", "reason"], [
        ["J-0001", "NBI-0003", 13.8, 100.4, "ปลูกได้ ", "6/3/2026", "ดินโล่ง"],
        ["J-0002", "NBI-0001", 13.9, 100.5, "ปลูกไม่ได้", "12/21/2026", "รันเวย์"],
    ])
    return {"pts": pts, "exp": exp, "judge": judge, "key": key, "out": tmp_path / "out.csv"}


def test_mdy_to_iso() -> None:
    assert mdy_to_iso("6/3/2026") == "2026-06-03"
    assert mdy_to_iso(" 11/21/2026 ") == "2026-11-21"
    for bad in ("21/2/26", "2026-06-03", "13/1/2026", ""):
        with pytest.raises(ValueError):
            mdy_to_iso(bad)


def test_parse_export_scores_reads_score_and_stops_at_species(case: dict) -> None:
    rows = parse_export_scores(case["exp"] / "P-D.csv")
    assert [(r["rank"], r["score"], r["level"]) for r in rows] == [(1, 0.61, "district"), (2, 0.55, "district")]
    assert parse_export_scores(case["exp"] / "P-Z.csv") == []


def test_future_date_without_override_raises(case: dict) -> None:
    with pytest.raises(ValueError, match="after"):
        build_points_table(case["pts"], case["exp"], case["judge"], case["key"], case["out"])


def test_points_table_scores_judgement_and_override(case: dict) -> None:
    before = case["judge"].read_bytes()
    df = build_points_table(case["pts"], case["exp"], case["judge"], case["key"], case["out"],
                            date_overrides={"J-0002": "2025-12-21"})
    assert case["judge"].read_bytes() == before  # human record untouched
    assert len(df) == 3
    r = df.set_index("point_id")
    assert (r.loc["NBI-0001", "score_province"], r.loc["NBI-0001", "score_district"]) == ("0.780", "0.610")
    assert (r.loc["NBI-0002", "score_district"], r.loc["NBI-0002", "judged"]) == ("", "no")
    assert r.loc["NBI-0003", "plantable"] == "ปลูกได้"  # trailing space stripped
    assert r.loc["NBI-0003", "image_date_iso"] == "2026-06-03"
    assert r.loc["NBI-0001", "image_date_iso"] == "2025-12-21"
    assert r.loc["NBI-0001", "image_date_raw"] == "12/21/2026"
    assert "override" in r.loc["NBI-0001", "date_note"]
    assert r.loc["NBI-0001", "ldd_edition"] == 2567
    # Rewriting in place keeps the base columns, so a second run gives the same file.
    build_points_table(case["out"], case["exp"], case["judge"], case["key"], case["out"],
                       date_overrides={"J-0002": "2025-12-21"})
    first = case["out"].read_bytes()
    build_points_table(case["out"], case["exp"], case["judge"], case["key"], case["out"],
                       date_overrides={"J-0002": "2025-12-21"})
    assert case["out"].read_bytes() == first


def test_key_mismatch_and_unknown_override_raise(case: dict) -> None:
    with pytest.raises(ValueError, match="unknown judge_id"):
        build_points_table(case["pts"], case["exp"], case["judge"], case["key"], case["out"],
                           date_overrides={"J-0002": "2025-12-21", "J-9999": "2025-01-01"})
    text = case["key"].read_text(encoding="utf-8-sig").replace("M405", "M101")
    case["key"].write_text(text, encoding="utf-8-sig")
    with pytest.raises(ValueError, match="disagree"):
        build_points_table(case["pts"], case["exp"], case["judge"], case["key"], case["out"],
                           date_overrides={"J-0002": "2025-12-21"})
