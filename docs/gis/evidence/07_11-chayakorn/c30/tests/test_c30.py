"""Fully synthetic unit and integration tests for the C30 workflow."""

from __future__ import annotations

import csv
import math
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyproj
import pytest
from shapely.geometry import box

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from c30_judge import KML_NS, build_judge_set
from c30_points import build_c30_points, classify_c23_code, load_c23_rules
from c30_summarize import PLANTABLE_NO, PLANTABLE_UNSURE, PLANTABLE_YES, summarize_judgements

BACKEND_RULES = REPO_ROOT / "ref" / "ldd_planting_81b64b0.py"
C23_RULES = REPO_ROOT / "ref" / "c23-ldd-rules.csv"


def _write_recommend_csv(
    path: Path,
    province: str,
    district: str,
    locations: list[tuple[int, float, float, float]],
) -> None:
    """Write a CSV matching exportRecommendCsv in ref/csv_main.js."""
    rows: list[list[object]] = [
        ["Planting recommendation", province, district],
        ["น้ำหนัก NDVI", 0.3],
        ["น้ำหนัก LST", 0.3],
        ["น้ำหนัก ประชากร", 0.25],
        ["น้ำหนัก เข้าถึงสีเขียว", 0.15],
        ["ปีข้อมูลประชากร (WorldPop)", 2020],
        [],
        ["Top Locations"],
        ["อันดับ", "Latitude", "Longitude", "Score"],
    ]
    for rank, lat, lon, score in locations:
        rows.append([rank, lat, lon, score])
    rows.extend([[], ["พันธุ์ไม้แนะนำ", "ภาคกลาง"]])

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(rows)


def _utm_to_wgs84(x: float, y: float) -> tuple[float, float]:
    tf = pyproj.Transformer.from_crs("EPSG:32647", "EPSG:4326", always_xy=True)
    lon, lat = tf.transform(x, y)
    return lat, lon


def _make_synthetic_ldd_zip(tmp_path: Path, zip_name: str = "ldd_synth.zip") -> Path:
    """Create a synthetic EPSG:32647 shapefile zip with 3 parcels."""
    shp_dir = tmp_path / "shp_build"
    shp_dir.mkdir(parents=True, exist_ok=True)
    shp_path = shp_dir / "landuse_synth.shp"

    gdf = gpd.GeoDataFrame(
        {"LU_CODE": ["U601", "A101/U201+Z999", "W101"]},
        geometry=[
            box(660000.0, 1530000.0, 660200.0, 1530200.0),
            box(660300.0, 1530000.0, 660500.0, 1530200.0),
            box(660600.0, 1530000.0, 660800.0, 1530200.0),
        ],
        crs="EPSG:32647",
    )
    gdf.to_file(shp_path, engine="pyogrio")

    zip_path = tmp_path / zip_name
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for member in shp_dir.glob("landuse_synth.*"):
            zf.write(member, arcname=member.name)
    return zip_path


def _make_cp874_zip(tmp_path: Path) -> Path:
    """Create a shapefile zip with Thai cp874 member names lacking UTF-8 flag."""
    shp_dir = tmp_path / "shp_cp874"
    shp_dir.mkdir(parents=True, exist_ok=True)
    shp_path = shp_dir / "lu_tmp.shp"

    gdf = gpd.GeoDataFrame(
        {"LU_CODE": ["U601"]},
        geometry=[box(660000.0, 1530000.0, 660200.0, 1530200.0)],
        crs="EPSG:32647",
    )
    gdf.to_file(shp_path, engine="pyogrio")

    thai_stem = "ที่ดิน"
    zip_path = tmp_path / "cp874_ldd.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for member in shp_dir.glob("lu_tmp.*"):
            raw_cp874 = f"{thai_stem}{member.suffix}".encode("cp874")
            cp437_name = raw_cp874.decode("cp437")
            zi = zipfile.ZipInfo(cp437_name)
            zi.flag_bits &= ~0x800
            zf.writestr(zi, member.read_bytes())
    return zip_path


def test_points_dedup_lookup_composite_missing_and_no_parcel(tmp_path: Path) -> None:
    zip_path = _make_synthetic_ldd_zip(tmp_path)
    export_dir = tmp_path / "export"

    lat_u601, lon_u601 = _utm_to_wgs84(660100.0, 1530100.0)
    lat_comp, lon_comp = _utm_to_wgs84(660400.0, 1530100.0)
    lat_w101, lon_w101 = _utm_to_wgs84(660700.0, 1530100.0)
    lat_none, lon_none = _utm_to_wgs84(661500.0, 1530100.0)

    # Province-level CSV shares the U601 point (same to 6 decimals) with district CSV.
    _write_recommend_csv(
        export_dir / "recommend_Nonthaburi_prov.csv",
        province="Nonthaburi",
        district="",
        locations=[
            (1, lat_u601, lon_u601, 0.91),
            (2, lat_w101, lon_w101, 0.85),
        ],
    )
    _write_recommend_csv(
        export_dir / "recommend_BangBuaThong.csv",
        province="Nonthaburi",
        district="บางบัวทอง",
        locations=[
            (1, round(lat_u601, 6), round(lon_u601, 6), 0.90),
            (2, lat_comp, lon_comp, 0.82),
            (3, lat_none, lon_none, 0.77),
        ],
    )

    out_points = tmp_path / "c30-points.csv"
    df = build_c30_points(
        export_dir=export_dir,
        out_csv=out_points,
        nonthaburi_zip=zip_path,
        bangkok_zip=zip_path,
        backend_rules_path=BACKEND_RULES,
        c23_rules_path=C23_RULES,
        ldd_dir=tmp_path / "ldd",
    )

    assert len(df) == 4
    assert list(df["point_id"]) == ["NBI-0001", "NBI-0002", "NBI-0003", "NBI-0004"]

    by_code = {row["lu_code"]: row for _, row in df.iterrows()}
    shared = by_code["U601"]
    assert shared["levels"] == "province;district"
    assert shared["district"] == "บางบัวทอง"
    assert shared["group_backend"] == "neutral"
    assert shared["group_c23"] == "neutral"
    assert pd.isna(shared["c23_missing_codes"]) or shared["c23_missing_codes"] == ""

    comp = by_code["A101/U201+Z999"]
    assert comp["levels"] == "district"
    assert comp["group_backend"] == "neutral"
    assert comp["group_c23"] == "neutral"
    assert comp["c23_missing_codes"] == "Z999"

    water = by_code["W101"]
    assert water["levels"] == "province"
    assert water["group_backend"] == "exclude"
    assert water["group_c23"] == "exclude"

    outside = by_code[""] if "" in by_code else df[df["lu_code"].fillna("") == ""].iloc[0]
    assert outside["group_backend"] == "no_parcel"
    assert outside["group_c23"] == "no_parcel"


def test_c23_composite_separators_and_priority() -> None:
    rules = load_c23_rules(C23_RULES)
    assert classify_c23_code("A200+Z999", rules) == ("prefer", ["Z999"])
    assert classify_c23_code("A200 W101", rules) == ("exclude", [])
    assert classify_c23_code("A101/U201", rules) == ("neutral", [])
    assert classify_c23_code("", rules) == ("no_parcel", [])


def test_cp874_zip_fallback_extracts_to_ldd_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cp874_zip = _make_cp874_zip(tmp_path)
    export_dir = tmp_path / "export"
    lat_u601, lon_u601 = _utm_to_wgs84(660100.0, 1530100.0)
    _write_recommend_csv(
        export_dir / "prov.csv",
        province="Nonthaburi",
        district="",
        locations=[(1, lat_u601, lon_u601, 0.88)],
    )

    import c30_points

    real_read_info = c30_points.pyogrio.read_info

    def fail_vsizip_read_info(path: str, *args, **kwargs):
        if str(path).startswith("/vsizip/"):
            raise RuntimeError("Simulated /vsizip/ cp874 failure")
        return real_read_info(path, *args, **kwargs)

    monkeypatch.setattr(c30_points.pyogrio, "read_info", fail_vsizip_read_info)

    ldd_dir = tmp_path / "ldd"
    out_points = tmp_path / "c30-points.csv"
    df = build_c30_points(
        export_dir=export_dir,
        out_csv=out_points,
        nonthaburi_zip=cp874_zip,
        bangkok_zip=cp874_zip,
        backend_rules_path=BACKEND_RULES,
        c23_rules_path=C23_RULES,
        ldd_dir=ldd_dir,
    )

    assert len(df) == 1
    assert df.iloc[0]["lu_code"] == "U601"
    extracted_files = list((ldd_dir / "nonthaburi").iterdir())
    assert any(p.suffix.lower() == ".shp" for p in extracted_files)
    assert all(p.suffix.lower() in {".shp", ".shx", ".dbf", ".prj", ".cpg"} for p in extracted_files)


def test_judge_determinism_blind_kml_circle_and_summary(tmp_path: Path) -> None:
    points_csv = tmp_path / "c30-points.csv"
    rows: list[dict[str, object]] = []
    # 1 exclude, 1 prefer, 1 no_parcel, and 25 neutral points in Nonthaburi
    base_lat, base_lon = 13.860000, 100.500000
    rows.append(
        {
            "point_id": "NBI-0001",
            "province": "Nonthaburi",
            "levels": "province;district",
            "district": "เมืองนนทบุรี",
            "rank": 1,
            "lat": base_lat,
            "lon": base_lon,
            "lu_code": "W101",
            "group_backend": "exclude",
            "group_c23": "exclude",
            "c23_missing_codes": "",
        }
    )
    rows.append(
        {
            "point_id": "NBI-0002",
            "province": "Nonthaburi",
            "levels": "district",
            "district": "เมืองนนทบุรี",
            "rank": 2,
            "lat": base_lat + 0.001,
            "lon": base_lon + 0.001,
            "lu_code": "A200",
            "group_backend": "neutral",
            "group_c23": "prefer",
            "c23_missing_codes": "",
        }
    )
    rows.append(
        {
            "point_id": "NBI-0003",
            "province": "Nonthaburi",
            "levels": "province",
            "district": "",
            "rank": 3,
            "lat": base_lat + 0.002,
            "lon": base_lon + 0.002,
            "lu_code": "",
            "group_backend": "no_parcel",
            "group_c23": "no_parcel",
            "c23_missing_codes": "",
        }
    )
    for idx in range(1, 26):
        rows.append(
            {
                "point_id": f"NBI-{idx + 3:04d}",
                "province": "Nonthaburi",
                "levels": "province" if idx <= 10 else "district",
                "district": "" if idx <= 10 else "ปากเกร็ด",
                "rank": idx,
                "lat": base_lat + 0.003 + idx * 0.0005,
                "lon": base_lon + 0.003 + idx * 0.0005,
                "lu_code": "U601",
                "group_backend": "neutral",
                "group_c23": "neutral",
                "c23_missing_codes": "",
            }
        )
    pd.DataFrame(rows).to_csv(points_csv, index=False, encoding="utf-8-sig")

    judge1 = tmp_path / "judge1.csv"
    kml1 = tmp_path / "judge1.kml"
    key1 = tmp_path / "key1.csv"
    build_judge_set(points_csv, judge1, kml1, key1, seed=6, neutral_per_province=20)

    judge2 = tmp_path / "judge2.csv"
    kml2 = tmp_path / "judge2.kml"
    key2 = tmp_path / "key2.csv"
    build_judge_set(points_csv, judge2, kml2, key2, seed=6, neutral_per_province=20)

    # Seed 6 determinism
    assert judge1.read_bytes() == judge2.read_bytes()
    assert key1.read_bytes() == key2.read_bytes()

    df_judge = pd.read_csv(judge1, encoding="utf-8-sig", keep_default_na=False)
    df_key = pd.read_csv(key1, encoding="utf-8-sig", keep_default_na=False)

    # 1 exclude + 1 prefer + 1 no_parcel (all no_parcel points are judged) + 20 neutral = 23
    assert len(df_judge) == 23
    assert "NBI-0003" in set(df_key["point_id"])
    assert {"NBI-0001", "NBI-0002"}.issubset(set(df_key["point_id"]))

    # Blind CSV columns & blank judgement fields
    assert list(df_judge.columns) == [
        "judge_id",
        "point_id",
        "lat",
        "lon",
        "plantable",
        "image_date",
        "reason",
    ]
    assert (df_judge["plantable"] == "").all()
    assert (df_judge["image_date"] == "").all()
    assert (df_judge["reason"] == "").all()

    # Blindness check on CSV and KML
    kml_text = kml1.read_text(encoding="utf-8")
    for secret in ("exclude", "prefer", "neutral", "no_parcel", "W101", "U601", "A200"):
        assert secret not in kml_text
        assert secret not in judge1.read_text(encoding="utf-8-sig")

    # KML circle radius ~10 m in EPSG:32647 with 64 vertices
    root = ET.fromstring(kml_text)
    ns = {"kml": KML_NS}
    placemarks = root.findall(".//kml:Placemark", ns)
    assert len(placemarks) == 46  # 23 pins + 23 polygons

    to_utm = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:32647", always_xy=True)
    first_pin_coords = placemarks[0].find(".//kml:Point/kml:coordinates", ns).text.strip()
    p_lon, p_lat, _ = [float(v) for v in first_pin_coords.split(",")]
    cx, cy = to_utm.transform(p_lon, p_lat)

    ring_text = placemarks[1].find(".//kml:LinearRing/kml:coordinates", ns).text.strip()
    ring_pts = [tuple(float(v) for v in tok.split(",")[:2]) for tok in ring_text.split()]
    assert len(ring_pts) == 65  # 64 unique vertices + closing vertex
    for v_lon, v_lat in ring_pts[:-1]:
        vx, vy = to_utm.transform(v_lon, v_lat)
        assert math.hypot(vx - cx, vy - cy) == pytest.approx(10.0, abs=1e-3)

    # Reject invalid or blank plantable value
    bad_summary = tmp_path / "summary_bad.csv"
    with pytest.raises(ValueError, match="Invalid plantable value"):
        summarize_judgements(judge1, key1, bad_summary)

    # Fill judge CSV and check summary percentages
    filled = df_judge.copy()
    for i in range(len(filled)):
        pid = filled.loc[i, "point_id"]
        if pid == "NBI-0001":
            filled.loc[i, "plantable"] = PLANTABLE_NO
        elif pid == "NBI-0002":
            filled.loc[i, "plantable"] = PLANTABLE_YES
        elif i % 3 == 0:
            filled.loc[i, "plantable"] = PLANTABLE_YES
        elif i % 3 == 1:
            filled.loc[i, "plantable"] = PLANTABLE_NO
        else:
            filled.loc[i, "plantable"] = PLANTABLE_UNSURE
    filled_csv = tmp_path / "judge_filled.csv"
    filled.to_csv(filled_csv, index=False, encoding="utf-8-sig")

    summary_csv = tmp_path / "c30-summary-tables.csv"
    df_sum = summarize_judgements(filled_csv, key1, summary_csv)
    assert not df_sum.empty

    # Shared NBI-0001 (exclude under both) must appear in both province and district levels
    prov_excl = df_sum[
        (df_sum["province"] == "Nonthaburi")
        & (df_sum["level"] == "province")
        & (df_sum["rule"] == "backend")
        & (df_sum["group"] == "exclude")
    ].iloc[0]
    assert prov_excl["not_plantable"] == "1 of 1 (100.0%)"

    dist_excl = df_sum[
        (df_sum["province"] == "Nonthaburi")
        & (df_sum["level"] == "district")
        & (df_sum["rule"] == "backend")
        & (df_sum["group"] == "exclude")
    ].iloc[0]
    assert dist_excl["not_plantable"] == "1 of 1 (100.0%)"

    # NBI-0002 is prefer under c23 (district only), 1 of 1 (100.0%) plantable
    dist_pref_c23 = df_sum[
        (df_sum["province"] == "Nonthaburi")
        & (df_sum["level"] == "district")
        & (df_sum["rule"] == "c23")
        & (df_sum["group"] == "prefer")
    ].iloc[0]
    assert dist_pref_c23["plantable"] == "1 of 1 (100.0%)"
