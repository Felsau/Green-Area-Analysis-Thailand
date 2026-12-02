"""Prepare a province-level tambon (admin3) GeoJSON from OCHA COD-AB Thailand admin3 shapefile.

Reads layer ``tha_admin3.shp`` from ``<ocha_shp_zip>`` (via fiona ``zip://`` URI), filters
features where ``adm1_name == <Province EN>``, matches each feature to a district in
``<districts.json>`` by Thai name (``district.properties.name_th.strip() == adm2_name1.strip()``),
and writes an EPSG:4326 GeoJSON FeatureCollection with coordinates unchanged.

Usage:
    python scripts/c21_tambon_prep.py <ocha_shp_zip> <districts.json> "<Province EN>" <out.geojson>
"""
from __future__ import annotations

import collections
import hashlib
import json
import sys
from pathlib import Path

import fiona


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def to_plain_geometry(geom) -> dict | None:
    if geom is None:
        return None
    if hasattr(geom, "__geo_interface__"):
        geom = geom.__geo_interface__
    return {
        "type": geom["type"],
        "coordinates": geom["coordinates"],
    }


def main() -> int:
    if len(sys.argv) != 5:
        print(
            'Usage: python scripts/c21_tambon_prep.py <ocha_shp_zip> <districts.json> "<Province EN>" <out.geojson>',
            file=sys.stderr,
        )
        return 1

    ocha_zip_path = Path(sys.argv[1])
    districts_path = Path(sys.argv[2])
    province = sys.argv[3]
    out_path = Path(sys.argv[4])

    zip_sha256 = compute_sha256(ocha_zip_path)
    print(f"Input ZIP SHA-256: {zip_sha256}")

    with districts_path.open("r", encoding="utf-8") as f:
        districts_data = json.load(f)

    province_districts = [
        feat
        for feat in districts_data.get("features", [])
        if (feat.get("properties") or {}).get("province") == province
    ]
    if not province_districts:
        print(f'No districts found for province "{province}" in {districts_path}.', file=sys.stderr)
        return 1

    district_by_th: dict[str, str] = {}
    all_district_names: list[str] = []
    for feat in province_districts:
        props = feat.get("properties") or {}
        name_en = str(props.get("name") or "").strip()
        name_th = str(props.get("name_th") or "").strip()
        all_district_names.append(name_en)
        if name_th and name_th not in district_by_th:
            district_by_th[name_th] = name_en

    zip_uri = f"zip://{ocha_zip_path.resolve().as_posix()}!tha_admin3.shp"
    tambon_counts: collections.Counter[str] = collections.Counter()
    unmatched_adm2: collections.Counter[tuple[str, str, str]] = collections.Counter()
    out_features: list[dict] = []

    with fiona.open(zip_uri) as src:
        for feat in src:
            props = feat.get("properties") or {}
            adm1_name = str(props.get("adm1_name") or "").strip()
            if adm1_name != province:
                continue

            adm2_pcode = str(props.get("adm2_pcode") or "").strip()
            adm2_name = str(props.get("adm2_name") or "").strip()
            adm2_name1 = str(props.get("adm2_name1") or "").strip()

            matched_district = district_by_th.get(adm2_name1)
            if matched_district is None:
                unmatched_adm2[(adm2_pcode, adm2_name, adm2_name1)] += 1
                continue

            geom = to_plain_geometry(feat.get("geometry"))
            if geom is None:
                continue

            tambon_counts[matched_district] += 1
            out_features.append(
                {
                    "type": "Feature",
                    "properties": {
                        "district": matched_district,
                        "adm2_pcode": adm2_pcode,
                        "adm2_name": adm2_name,
                        "adm2_name1": adm2_name1,
                        "adm3_pcode": str(props.get("adm3_pcode") or "").strip(),
                        "adm3_name": str(props.get("adm3_name") or "").strip(),
                        "adm3_name1": str(props.get("adm3_name1") or "").strip(),
                    },
                    "geometry": geom,
                }
            )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": out_features}, f, ensure_ascii=False)

    print(f"Province: {province} | Districts: {len(all_district_names)} | Matched tambons: {len(out_features)}")
    print("Tambons per district:")
    for dist_name in sorted(all_district_names):
        print(f"  {dist_name}: {tambon_counts[dist_name]}")

    districts_no_tambon = [d for d in sorted(all_district_names) if tambon_counts[d] == 0]
    print(f"OCHA adm2 with no matching district ({len(unmatched_adm2)}):")
    if unmatched_adm2:
        for (pcode, en, th), cnt in sorted(unmatched_adm2.items()):
            print(f"  {pcode} | {en} | {th} ({cnt} tambons)")
    else:
        print("  (none)")

    print(f"Districts with no tambon ({len(districts_no_tambon)}):")
    if districts_no_tambon:
        for d in districts_no_tambon:
            print(f"  {d}")
    else:
        print("  (none)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
