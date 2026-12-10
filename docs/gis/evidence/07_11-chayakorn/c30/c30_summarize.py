"""Join completed c30-judge.csv with c30-judge-key.csv and write summary tables."""

from __future__ import annotations

import argparse
import csv
import datetime
from pathlib import Path
from typing import Any

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent

PLANTABLE_YES = "ปลูกได้"
PLANTABLE_NO = "ปลูกไม่ได้"
PLANTABLE_UNSURE = "ไม่แน่ใจ"
ALLOWED_PLANTABLE = {PLANTABLE_YES, PLANTABLE_NO, PLANTABLE_UNSURE}

GROUP_ORDER = ("exclude", "prefer", "neutral", "no_parcel")
LEVEL_ORDER = ("province", "district")

SUMMARY_COLUMNS = [
    "province",
    "level",
    "rule",
    "group",
    "total",
    "plantable_count",
    "not_plantable_count",
    "unsure_count",
    "plantable",
    "not_plantable",
    "unsure",
]


def _format_count_pct(count: int, total: int) -> str:
    pct = (100.0 * count / total) if total > 0 else 0.0
    return f"{count} of {total} ({pct:.1f}%)"


def summarize_judgements(
    judge_csv: Path,
    key_csv: Path,
    out_csv: Path,
) -> pd.DataFrame:
    """Validate judged rows, join with key, and write c30-summary-tables.csv."""
    with Path(judge_csv).open("r", encoding="utf-8-sig", newline="") as f:
        judge_rows = list(csv.DictReader(f))
    with Path(key_csv).open("r", encoding="utf-8-sig", newline="") as f:
        key_rows = list(csv.DictReader(f))

    key_by_id = {row["judge_id"].strip(): row for row in key_rows}
    seen_ids: set[str] = set()
    joined_records: list[dict[str, Any]] = []

    for row in judge_rows:
        jid = (row.get("judge_id") or "").strip()
        if not jid:
            raise ValueError("Encountered empty judge_id in judge CSV.")
        if jid in seen_ids:
            raise ValueError(f"Duplicate judge_id in judge CSV: {ascii(jid)}")
        seen_ids.add(jid)

        if jid not in key_by_id:
            raise ValueError(f"judge_id {ascii(jid)} not found in key CSV.")

        val = (row.get("plantable") or "").strip()
        if val not in ALLOWED_PLANTABLE:
            raise ValueError(
                f"Invalid plantable value for judge_id={ascii(jid)}: {ascii(val)}. "
                "Expected one of the 3 allowed Thai values."
            )

        key_row = key_by_id[jid]
        levels = [lv.strip() for lv in (key_row.get("levels") or "").split(";") if lv.strip()]
        for lv in levels:
            joined_records.append(
                {
                    "province": key_row["province"].strip(),
                    "level": lv,
                    "group_backend": key_row["group_backend"].strip(),
                    "group_c23": key_row["group_c23"].strip(),
                    "plantable": val,
                }
            )

    provinces = sorted({rec["province"] for rec in joined_records})
    summary_rows: list[dict[str, Any]] = []

    for prov in provinces:
        for lv in LEVEL_ORDER:
            lv_recs = [r for r in joined_records if r["province"] == prov and r["level"] == lv]
            if not lv_recs:
                continue
            for rule_name, col_name in (("backend", "group_backend"), ("c23", "group_c23")):
                present_groups = {r[col_name] for r in lv_recs}
                ordered_groups = [g for g in GROUP_ORDER if g in present_groups]
                ordered_groups.extend(sorted(present_groups - set(GROUP_ORDER)))
                for grp in ordered_groups:
                    grp_recs = [r for r in lv_recs if r[col_name] == grp]
                    total = len(grp_recs)
                    n_yes = sum(1 for r in grp_recs if r["plantable"] == PLANTABLE_YES)
                    n_no = sum(1 for r in grp_recs if r["plantable"] == PLANTABLE_NO)
                    n_unsure = sum(1 for r in grp_recs if r["plantable"] == PLANTABLE_UNSURE)
                    summary_rows.append(
                        {
                            "province": prov,
                            "level": lv,
                            "rule": rule_name,
                            "group": grp,
                            "total": total,
                            "plantable_count": n_yes,
                            "not_plantable_count": n_no,
                            "unsure_count": n_unsure,
                            "plantable": _format_count_pct(n_yes, total),
                            "not_plantable": _format_count_pct(n_no, total),
                            "unsure": _format_count_pct(n_unsure, total),
                        }
                    )

    df = pd.DataFrame(summary_rows, columns=SUMMARY_COLUMNS)
    out_csv = Path(out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_csv, index=False, encoding="utf-8-sig")
    return df


# ---------------------------------------------------------------------------
# One row per point (c30-points.csv): base columns from c30_points.py plus the
# score/rank from every export it came from, and the human judgement if any.
# ---------------------------------------------------------------------------

BASE_COLUMNS = [
    "point_id", "province", "levels", "district", "rank", "lat", "lon",
    "lu_code", "group_backend", "group_c23", "c23_missing_codes",
]
LDD_EDITION = {"Bangkok Metropolis": 2566, "Nonthaburi": 2567}
POINT_COLUMNS = BASE_COLUMNS[:4] + [
    "ldd_edition", "rank_province", "score_province", "rank_district", "score_district",
] + BASE_COLUMNS[4:] + [
    "judged", "judge_id", "plantable", "image_date_iso", "image_date_raw", "date_note", "reason",
]
LATEST_IMAGE_DATE = "2026-12-10"


def parse_export_scores(csv_path: Path) -> list[dict[str, Any]]:
    """Read the Top Locations table (rank, lat, lon, score) of one exported CSV."""
    with Path(csv_path).open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    if not rows or rows[0][0].strip() != "Planting recommendation":
        raise ValueError(f"Unexpected export header in {csv_path.name}")
    province = rows[0][1].strip()
    district = rows[0][2].strip() if len(rows[0]) > 2 else ""
    out: list[dict[str, Any]] = []
    start = None
    for i, row in enumerate(rows):
        if len(row) >= 4 and row[1].strip().lower() == "latitude" and row[3].strip().lower() == "score":
            start = i + 1
            break
    if start is None:
        return out
    for row in rows[start:]:
        if len(row) < 4 or not row[0].strip():
            break
        try:
            out.append({
                "province": province,
                "level": "district" if district else "province",
                "district": district,
                "rank": int(float(row[0])),
                "lat": float(row[1]),
                "lon": float(row[2]),
                "score": float(row[3]),
            })
        except ValueError:
            break
    return out


def mdy_to_iso(value: str) -> str:
    """'6/3/2026' (month/day/year, 4-digit year) -> '2026-06-03'. Raises on anything else."""
    parts = (value or "").strip().split("/")
    if len(parts) != 3 or len(parts[2]) != 4:
        raise ValueError(f"image_date is not m/d/yyyy: {ascii(value)}")
    m, d, y = (int(x) for x in parts)
    return f"{datetime.date(y, m, d):%Y-%m-%d}"


def build_points_table(
    points_csv: Path,
    export_dir: Path,
    judge_csv: Path,
    key_csv: Path,
    out_csv: Path,
    date_overrides: dict[str, str] | None = None,
    latest_date: str = LATEST_IMAGE_DATE,
) -> pd.DataFrame:
    """Write one row per deduplicated point with scores per level and the judgement.

    The judge CSV is the human record and is only read. image_date is converted from
    m/d/yyyy to ISO in the output; date_overrides {judge_id: 'YYYY-MM-DD'} replaces a
    value the judge confirmed in chat (the raw value is kept in image_date_raw and the
    change is noted in date_note). An ISO date after latest_date raises.
    """
    date_overrides = dict(date_overrides or {})
    base = pd.read_csv(points_csv, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    base = base[BASE_COLUMNS]

    scores: dict[tuple[str, str, str], dict[str, list[str]]] = {}
    for path in sorted(Path(export_dir).glob("*.csv")):
        for r in parse_export_scores(path):
            k = (r["province"], f"{round(r['lat'], 6)}", f"{round(r['lon'], 6)}")
            slot = scores.setdefault(k, {"rank_province": [], "score_province": [],
                                         "rank_district": [], "score_district": []})
            slot[f"rank_{r['level']}"].append(str(r["rank"]))
            slot[f"score_{r['level']}"].append(f"{r['score']:.3f}")

    with Path(judge_csv).open("r", encoding="utf-8-sig", newline="") as f:
        judge = {r["judge_id"].strip(): r for r in csv.DictReader(f)}
    with Path(key_csv).open("r", encoding="utf-8-sig", newline="") as f:
        key_by_point = {r["point_id"].strip(): r for r in csv.DictReader(f)}
    unknown = set(date_overrides) - set(judge)
    if unknown:
        raise ValueError(f"date override for unknown judge_id: {sorted(unknown)}")

    records = []
    for _, pt in base.iterrows():
        rec = {c: pt[c] for c in BASE_COLUMNS}
        rec["ldd_edition"] = LDD_EDITION.get(pt["province"], "")
        k = (pt["province"], f"{round(float(pt['lat']), 6)}", f"{round(float(pt['lon']), 6)}")
        slot = scores.get(k)
        if slot is None:
            raise ValueError(f"point {pt['point_id']} not found in any export")
        for col, vals in slot.items():
            rec[col] = ";".join(vals)
        for col in ("judged", "judge_id", "plantable", "image_date_iso", "image_date_raw",
                    "date_note", "reason"):
            rec[col] = ""
        rec["judged"] = "no"
        key_row = key_by_point.get(pt["point_id"])
        if key_row is not None:
            jid = key_row["judge_id"].strip()
            for c in ("lat", "lon", "lu_code", "group_backend", "group_c23"):
                if key_row[c].strip() != str(pt[c]).strip():
                    raise ValueError(f"key and points disagree on {c} for {pt['point_id']}")
            j = judge[jid]
            if j["point_id"].strip() != pt["point_id"]:
                raise ValueError(f"judge row {jid} points to {j['point_id']}")
            val = j["plantable"].strip()
            if val not in ALLOWED_PLANTABLE:
                raise ValueError(f"Invalid plantable for {jid}: {ascii(val)}")
            raw = j["image_date"].strip()
            if jid in date_overrides:
                iso = f"{datetime.date.fromisoformat(date_overrides[jid]):%Y-%m-%d}"
                rec["date_note"] = (f"override confirmed by the judge in chat; "
                                    f"raw {raw} is after {latest_date}")
            else:
                iso = mdy_to_iso(raw)
            if iso > latest_date:
                raise ValueError(f"image_date {iso} of {jid} is after {latest_date}")
            rec.update({"judged": "yes", "judge_id": jid, "plantable": val,
                        "image_date_iso": iso, "image_date_raw": raw,
                        "reason": (j.get("reason") or "").strip()})
        records.append(rec)

    judged_ids = {r["judge_id"] for r in records if r["judged"] == "yes"}
    if judged_ids != set(judge):
        raise ValueError(f"judge rows without a point: {sorted(set(judge) - judged_ids)}")
    df = pd.DataFrame(records, columns=POINT_COLUMNS)
    out_csv = Path(out_csv)
    tmp = out_csv.with_suffix(".tmp")
    df.to_csv(tmp, index=False, encoding="utf-8-sig")
    tmp.replace(out_csv)
    return df


def _parse_override(text: str) -> tuple[str, str]:
    jid, _, iso = text.partition("=")
    if not jid or not iso:
        raise argparse.ArgumentTypeError("expected JUDGE_ID=YYYY-MM-DD")
    return jid.strip(), iso.strip()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Summarize C30 judgements by province/level/rule.")
    parser.add_argument("--judge", type=Path, default=BASE_DIR / "c30-judge.csv")
    parser.add_argument("--key", type=Path, default=BASE_DIR / "c30-judge-key.csv")
    parser.add_argument("--out", type=Path, default=BASE_DIR / "c30-summary-tables.csv")
    parser.add_argument("--points", type=Path, default=BASE_DIR / "c30-points.csv",
                        help="c30_points.py output; rewritten in place with scores and judgements")
    parser.add_argument("--export-dir", type=Path, default=BASE_DIR / "export")
    parser.add_argument("--date-override", type=_parse_override, action="append", default=[],
                        help="JUDGE_ID=YYYY-MM-DD confirmed by the judge (output only)")
    args = parser.parse_args(argv)

    df = summarize_judgements(judge_csv=args.judge, key_csv=args.key, out_csv=args.out)
    print(f"Wrote {len(df)} summary rows to {args.out.name}")
    pts = build_points_table(args.points, args.export_dir, args.judge, args.key, args.points,
                             date_overrides=dict(args.date_override))
    print(f"Wrote {len(pts)} points ({(pts['judged'] == 'yes').sum()} judged) to {args.points.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
