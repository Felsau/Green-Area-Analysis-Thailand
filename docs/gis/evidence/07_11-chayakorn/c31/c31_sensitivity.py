"""C31 sensitivity (not the main result): FAO-style removal that keeps rubber.

pct_fao = (canopy_m2 - (A3_total + A4 - A302_pure)) / province_m2
i.e. remove oil palm, other A3 tree crops and fruit trees (A4) but keep pure rubber (A302)
parcels, because FAO FRA counts rubber-wood plantations as Forest (SRC-01 p.4 note 7). Mixed codes that include A302 stay
removed. Main result (task / RFD definition) stays pct_main from c31-recalc.csv.

Usage: python -I c31_sensitivity.py  (reads c31-recalc.csv, c31-ldd-breakdown.csv,
       c31-crop-split.csv; writes c31-sensitivity.csv)
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent
TARGET = 30.0


def main() -> int:
    rec = pd.read_csv(BASE / "c31-recalc.csv", encoding="utf-8-sig")
    bd = pd.read_csv(BASE / "c31-ldd-breakdown.csv", encoding="utf-8-sig")
    cs = pd.read_csv(BASE / "c31-crop-split.csv", encoding="utf-8-sig")
    df = rec.merge(bd[["province", "A3_total_m2", "A4_m2"]], on="province", validate="1:1") \
            .merge(cs[["province", "A302_pure_m2", "A303_pure_m2", "A311_any_m2"]], on="province", validate="1:1")
    removed_fao = df["A3_total_m2"] + df["A4_m2"] - df["A302_pure_m2"]
    df["removed_fao_m2"] = removed_fao.round(2)
    df["pct_fao"] = ((df["canopy_m2"] - removed_fao).clip(lower=0) / df["province_m2"] * 100).round(1)
    df["rubber_pct_points"] = (df["A302_pure_m2"] / df["province_m2"] * 100).round(1)
    df["fao_below_30"] = df["pct_fao"] < TARGET
    df["main_below_30"] = df["pct_main"] < TARGET
    cols = ["province", "ldd_year", "canopy_pct", "pct_main", "pct_fao", "rubber_pct_points",
            "main_below_30", "fao_below_30", "A302_pure_m2", "A303_pure_m2", "A311_any_m2"]
    df[cols].to_csv(BASE / "c31-sensitivity.csv", index=False, encoding="utf-8-sig")
    for _, r in df[cols].iterrows():
        print(f"{r['province']}: canopy {r['canopy_pct']} main {r['pct_main']} fao {r['pct_fao']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
