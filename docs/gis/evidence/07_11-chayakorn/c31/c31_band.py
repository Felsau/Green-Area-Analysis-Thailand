"""C31-2: count provinces below, near (cannot conclude) or above the 30% target.

A province counts as "cannot conclude" when its remaining canopy is within 1 point of the
target on either side: 29.0 <= pct <= 31.0 (both ends included), the same width on both sides, as the
C31-2 work sheet sets it.

Only provinces whose canopy before removal is above 30% are counted (11 provinces; Bangkok
starts at 22.2% and is left out, as in c31-summary.md).

Values are computed from the unrounded areas and rounded to 1 decimal, and the class is taken
from the rounded value, so a province shown as 29.0% or 31.0% is always "cannot conclude":
- main: (canopy_m2 - A3_total - A4) / province_m2  (= canopy_m2_main in c31-recalc.csv)
- FAO:  (canopy_m2 - (A3_total + A4 - A302_pure)) / province_m2  (same rule as c31_sensitivity.py)

Usage: python -I c31_band.py  (reads c31-recalc.csv, c31-ldd-breakdown.csv, c31-crop-split.csv;
       writes c31-band.csv and prints the counts)
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent
TARGET = 30.0
MARGIN = 1.0
LABELS = {"below": "ต่ำกว่าเกณฑ์", "inconclusive": "ยังสรุปไม่ได้", "above": "เกินเกณฑ์"}


def classify(pct: float, target: float = TARGET, margin: float = MARGIN) -> str:
    """Return 'below', 'inconclusive' or 'above' for a canopy percentage."""
    low, high = target - margin, target + margin
    if pct < low:
        return "below"
    if pct > high:
        return "above"
    return "inconclusive"


def build_band(rec: pd.DataFrame, bd: pd.DataFrame, cs: pd.DataFrame) -> pd.DataFrame:
    """One row per province that starts above the target, with both definitions classified."""
    df = rec.merge(bd[["province", "A3_total_m2", "A4_m2"]], on="province", validate="1:1") \
            .merge(cs[["province", "A302_pure_m2"]], on="province", validate="1:1")
    df = df[df["canopy_m2"] / df["province_m2"] * 100 > TARGET].copy()
    main = (df["canopy_m2"] - df["A3_total_m2"] - df["A4_m2"]).clip(lower=0) / df["province_m2"] * 100
    fao = (df["canopy_m2"] - (df["A3_total_m2"] + df["A4_m2"] - df["A302_pure_m2"])).clip(lower=0) / df["province_m2"] * 100
    out = pd.DataFrame({
        "province": df["province"],
        "ldd_year": df["ldd_year"],
        "canopy_pct": (df["canopy_m2"] / df["province_m2"] * 100).round(1),
        "pct_main": main.round(1),
        "band_main": [classify(v) for v in main.round(1)],
        "pct_fao": fao.round(1),
        "band_fao": [classify(v) for v in fao.round(1)],
    })
    return out.reset_index(drop=True)


def counts(band: pd.DataFrame, column: str) -> dict[str, int]:
    """Number of provinces per class, always with all three keys."""
    found = band[column].value_counts().to_dict()
    return {key: int(found.get(key, 0)) for key in ("below", "inconclusive", "above")}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    rec = pd.read_csv(BASE / "c31-recalc.csv", encoding="utf-8-sig")
    bd = pd.read_csv(BASE / "c31-ldd-breakdown.csv", encoding="utf-8-sig")
    cs = pd.read_csv(BASE / "c31-crop-split.csv", encoding="utf-8-sig")
    band = build_band(rec, bd, cs)
    band.to_csv(BASE / "c31-band.csv", index=False, encoding="utf-8-sig")
    total = len(band)
    print(f"band {TARGET - MARGIN:.1f}-{TARGET + MARGIN:.1f}% · provinces counted: {total}")
    for column, name in (("band_main", "main"), ("band_fao", "FAO")):
        c = counts(band, column)
        names = {k: ", ".join(band.loc[band[column] == k, "province"]) for k in c}
        print(f"{name}: " + " · ".join(f"{LABELS[k]} {c[k]}/{total} ({names[k]})" for k in c))
    return 0


if __name__ == "__main__":
    sys.exit(main())
