"""Build blind closed-group judgement set (CSV, KML with 10m circles, and scoring key).

Closed group = every point excluded by any rule + every prefer point + every no_parcel point
+ neutral points sampled with seed 6 (20 per province), shuffled with seed 6.
no_parcel points are all included because classify_code treats a point with no LDD parcel as
neutral; judging all of them shows whether non-plantable points slip through that way.
They are summarized as their own group.
"""

from __future__ import annotations

import argparse
import csv
import math
import random
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pyproj

BASE_DIR = Path(__file__).resolve().parent

JUDGE_COLUMNS = [
    "judge_id",
    "point_id",
    "lat",
    "lon",
    "plantable",
    "image_date",
    "reason",
]

KEY_COLUMNS = [
    "judge_id",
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

KML_NS = "http://www.opengis.net/kml/2.2"
CIRCLE_RADIUS_M = 10.0
CIRCLE_VERTICES = 64


def _safe_console(value: Any) -> str:
    return ascii(str(value))


def _circle_coords_wgs84(
    lat: float,
    lon: float,
    to_utm: pyproj.Transformer,
    to_wgs: pyproj.Transformer,
    radius_m: float = CIRCLE_RADIUS_M,
    n_vertices: int = CIRCLE_VERTICES,
) -> list[tuple[float, float]]:
    """Compute a circle polygon in EPSG:32647 and transform vertices back to EPSG:4326."""
    cx, cy = to_utm.transform(lon, lat)
    ring: list[tuple[float, float]] = []
    for k in range(n_vertices):
        angle = 2.0 * math.pi * k / n_vertices
        vx = cx + radius_m * math.cos(angle)
        vy = cy + radius_m * math.sin(angle)
        v_lon, v_lat = to_wgs.transform(vx, vy)
        ring.append((v_lon, v_lat))
    ring.append(ring[0])
    return ring


def _write_judge_kml(rows: list[dict[str, Any]], out_kml: Path) -> None:
    """Write blind KML with one pin and one 10 m circle polygon per judge_id."""
    to_utm = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:32647", always_xy=True)
    to_wgs = pyproj.Transformer.from_crs("EPSG:32647", "EPSG:4326", always_xy=True)

    ET.register_namespace("", KML_NS)
    kml = ET.Element(f"{{{KML_NS}}}kml")
    doc = ET.SubElement(kml, f"{{{KML_NS}}}Document")
    ET.SubElement(doc, f"{{{KML_NS}}}name").text = "c30-judge"

    style = ET.SubElement(doc, f"{{{KML_NS}}}Style", id="circle10m")
    line_style = ET.SubElement(style, f"{{{KML_NS}}}LineStyle")
    ET.SubElement(line_style, f"{{{KML_NS}}}color").text = "ff00ffff"
    ET.SubElement(line_style, f"{{{KML_NS}}}width").text = "2"
    poly_style = ET.SubElement(style, f"{{{KML_NS}}}PolyStyle")
    ET.SubElement(poly_style, f"{{{KML_NS}}}fill").text = "0"
    ET.SubElement(poly_style, f"{{{KML_NS}}}outline").text = "1"

    for row in rows:
        jid = row["judge_id"]
        lat = float(row["lat"])
        lon = float(row["lon"])

        pin_pm = ET.SubElement(doc, f"{{{KML_NS}}}Placemark")
        ET.SubElement(pin_pm, f"{{{KML_NS}}}name").text = jid
        point_el = ET.SubElement(pin_pm, f"{{{KML_NS}}}Point")
        ET.SubElement(point_el, f"{{{KML_NS}}}coordinates").text = f"{lon:.8f},{lat:.8f},0"

        ring = _circle_coords_wgs84(lat=lat, lon=lon, to_utm=to_utm, to_wgs=to_wgs)
        coord_text = " ".join(f"{v_lon:.8f},{v_lat:.8f},0" for v_lon, v_lat in ring)

        poly_pm = ET.SubElement(doc, f"{{{KML_NS}}}Placemark")
        ET.SubElement(poly_pm, f"{{{KML_NS}}}name").text = f"{jid} 10m"
        ET.SubElement(poly_pm, f"{{{KML_NS}}}styleUrl").text = "#circle10m"
        poly_el = ET.SubElement(poly_pm, f"{{{KML_NS}}}Polygon")
        outer = ET.SubElement(poly_el, f"{{{KML_NS}}}outerBoundaryIs")
        lr = ET.SubElement(outer, f"{{{KML_NS}}}LinearRing")
        ET.SubElement(lr, f"{{{KML_NS}}}coordinates").text = coord_text

    out_kml.parent.mkdir(parents=True, exist_ok=True)
    tree = ET.ElementTree(kml)
    ET.indent(tree, space="  ")
    tree.write(out_kml, encoding="utf-8", xml_declaration=True)


def build_judge_set(
    points_csv: Path,
    out_judge_csv: Path,
    out_kml: Path,
    out_key_csv: Path,
    seed: int = 6,
    neutral_per_province: int = 20,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Build blind judgement CSV, KML, and key CSV from c30-points.csv."""
    with Path(points_csv).open("r", encoding="utf-8-sig", newline="") as f:
        points = list(csv.DictReader(f))

    points.sort(key=lambda r: r["point_id"])

    selected: list[dict[str, Any]] = []
    neutrals_by_prov: dict[str, list[dict[str, Any]]] = {}

    for pt in points:
        gb = (pt.get("group_backend") or "").strip().lower()
        gc = (pt.get("group_c23") or "").strip().lower()

        if gb == "exclude" or gc == "exclude" or gb == "prefer" or gc == "prefer":
            selected.append(pt)
        elif gb == "no_parcel" or gc == "no_parcel":
            # Every no_parcel point is judged (not sampled): classify_code counts a point with
            # no LDD parcel as neutral, so we check whether non-plantable points slip through.
            selected.append(pt)
        elif gb == "neutral" or gc == "neutral":
            prov = (pt.get("province") or "").strip()
            neutrals_by_prov.setdefault(prov, []).append(pt)

    notes: list[str] = []
    sample_rng = random.Random(seed)
    for prov in sorted(neutrals_by_prov.keys()):
        pool = neutrals_by_prov[prov]
        if len(pool) <= neutral_per_province:
            picked = list(pool)
            if len(pool) < neutral_per_province:
                note = (
                    f"Note: province {_safe_console(prov)} has {len(pool)} neutral points "
                    f"(< {neutral_per_province}); took all."
                )
                notes.append(note)
                print(note)
        else:
            picked = sample_rng.sample(pool, neutral_per_province)
        selected.extend(picked)

    selected.sort(key=lambda r: r["point_id"])
    random.Random(seed).shuffle(selected)

    key_rows: list[dict[str, Any]] = []
    judge_rows: list[dict[str, Any]] = []
    for idx, pt in enumerate(selected, start=1):
        jid = f"J-{idx:04d}"
        key_rows.append(
            {
                "judge_id": jid,
                "point_id": pt["point_id"],
                "province": pt["province"],
                "levels": pt["levels"],
                "district": pt["district"],
                "rank": pt["rank"],
                "lat": pt["lat"],
                "lon": pt["lon"],
                "lu_code": pt["lu_code"],
                "group_backend": pt["group_backend"],
                "group_c23": pt["group_c23"],
                "c23_missing_codes": pt.get("c23_missing_codes", ""),
            }
        )
        judge_rows.append(
            {
                "judge_id": jid,
                "point_id": pt["point_id"],
                "lat": pt["lat"],
                "lon": pt["lon"],
                "plantable": "",
                "image_date": "",
                "reason": "",
            }
        )

    out_judge_csv = Path(out_judge_csv)
    out_judge_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_judge_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=JUDGE_COLUMNS)
        writer.writeheader()
        writer.writerows(judge_rows)

    out_key_csv = Path(out_key_csv)
    out_key_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_key_csv.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=KEY_COLUMNS)
        writer.writeheader()
        writer.writerows(key_rows)

    _write_judge_kml(judge_rows, Path(out_kml))
    return key_rows, notes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build blind C30 judgement CSV, KML, and key.")
    parser.add_argument("--points", type=Path, default=BASE_DIR / "c30-points.csv")
    parser.add_argument("--out-csv", type=Path, default=BASE_DIR / "c30-judge.csv")
    parser.add_argument("--out-kml", type=Path, default=BASE_DIR / "c30-judge.kml")
    parser.add_argument("--out-key", type=Path, default=BASE_DIR / "c30-judge-key.csv")
    parser.add_argument("--seed", type=int, default=6)
    parser.add_argument("--neutral-per-province", type=int, default=20)
    args = parser.parse_args(argv)

    rows, _ = build_judge_set(
        points_csv=args.points,
        out_judge_csv=args.out_csv,
        out_kml=args.out_kml,
        out_key_csv=args.out_key,
        seed=args.seed,
        neutral_per_province=args.neutral_per_province,
    )
    print(f"Wrote {len(rows)} blind judge records to {args.out_csv} and {args.out_kml}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
