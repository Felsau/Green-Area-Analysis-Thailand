"""C33 step 3: LDD code and rule group for every exported planting point.

Reuses the C30 code unchanged (c30_points.py, c30_summarize.py) so both rounds use one method:
deduplicate the exports, look the point up in the province's local LDD package, then classify
the code with classify_code (backend rule) and with the `proposed` column of c23-ldd-rules.csv.

    python -I -B c33_points.py --c30-dir <c30 scripts> --packages <ldd-77 folder> --work <temp folder>

The LDD layer is unpacked into --work, which must stay outside the evidence folder.
"""

from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import importlib.util
import json
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REGISTRY = HERE / "ref" / "gee_assets_fc97d7a.json"
BACKEND_RULES = HERE / "ref" / "ldd_planting_fc97d7a.py"
C23_RULES = HERE / "ref" / "c23-ldd-rules.csv"
CODE_FIELD = "LU_CODE"  # the registry's column name; the lookup raises if a package lacks it

# province -> (id prefix, package file, layer inside it, edition year of the package)
PACKAGES = {
    "Samut Prakan": ("SPK", "สมุทรปราการ2567.zip", "LU_SPK_2567", 2567),
    "Phra Nakhon Si Ayutthaya": ("AYA", "พระนครศรีอยุธยา2568.zip", "LU_AYU_2568", 2568),
    "Chon Buri": ("CBI", "ชลบุรี2567.zip", "LU_CBI_2567", 2567),
}

# c30-points.csv columns (same order) plus the LDD source and the edition check.
COLUMNS = [
    "point_id", "province", "levels", "district", "ldd_edition",
    "rank_province", "score_province", "rank_district", "score_district",
    "rank", "lat", "lon", "lu_code", "group_backend", "group_c23", "c23_missing_codes",
    "judged", "judge_id", "plantable", "image_date_iso", "image_date_raw", "date_note", "reason",
    "ldd_source", "registry_edition",
]


def load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def export_scores(c30_summarize, export_dir: Path) -> dict:
    """(province, lat, lon) -> rank and score per level, as c30_summarize builds them."""
    scores: dict = {}
    for path in sorted(export_dir.glob("*.csv")):
        for r in c30_summarize.parse_export_scores(path):
            slot = scores.setdefault((r["province"], round(r["lat"], 6), round(r["lon"], 6)),
                                     collections.defaultdict(list))
            slot[f"rank_{r['level']}"].append(str(r["rank"]))
            slot[f"score_{r['level']}"].append(f"{r['score']:.3f}")
    return scores


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--c30-dir", type=Path, required=True)
    parser.add_argument("--packages", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=HERE / "c33-points.csv")
    args = parser.parse_args()
    if args.work.resolve().is_relative_to(HERE):
        raise SystemExit("--work must be outside the evidence folder (LDD data is never committed)")

    c30 = load(args.c30_dir / "c30_points.py")
    c30_summarize = load(args.c30_dir / "c30_summarize.py")
    c30._province_prefix = lambda province: PACKAGES[province][0]  # readable ids, not first letters
    classify_code = c30.load_classify_code(BACKEND_RULES)
    c23_rules = c30.load_c23_rules(C23_RULES)
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))["provinces"]

    points = c30.read_and_dedup_exports(HERE / "export")
    scores = export_scores(c30_summarize, HERE / "export")
    rows = []
    for province, (_, package, layer, edition) in PACKAGES.items():
        subset = [p for p in points if p["province"] == province]
        zip_path = args.packages / package
        with zipfile.ZipFile(zip_path) as zf:  # the layer must be the one named above
            stems = {Path(c30._decode_zip_member_name(i)).stem for i in zf.infolist()}
        if layer not in stems:
            raise SystemExit(f"{layer} is not in the package for {province}")
        codes = c30.lookup_ldd_codes(subset, zip_path, layer, args.work,
                                     layer_override=layer, code_field_override=CODE_FIELD)
        digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
        print(f"{province}: {len(subset)} points, {len(codes)} in a parcel, {layer}, "
              f"registry {registry[province]['year_be']}, package sha256 {digest}")
        for i, p in enumerate(subset):
            code = codes.get(i, "")
            c23, missing = c30.classify_c23_code(code, c23_rules)
            slot = scores[(province, round(p["lat"], 6), round(p["lon"], 6))]
            rows.append({
                **{k: p[k] for k in ("point_id", "province", "levels", "district", "rank", "lat", "lon")},
                **{k: ";".join(slot[k]) for k in ("rank_province", "score_province",
                                                 "rank_district", "score_district")},
                "lu_code": code,
                "group_backend": classify_code(code) if code else c30.NO_PARCEL,
                "group_c23": c23,
                "c23_missing_codes": ";".join(missing),
                "judged": "no",
                "ldd_source": f"ldd-77/{layer}",
                "ldd_edition": edition,
                "registry_edition": registry[province]["year_be"],
            })

    rows.sort(key=lambda r: r["point_id"])
    with args.out.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, restval="")
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {len(rows)} points to {args.out.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
