"""How much the preliminary AI numbers move if the points with only trees or shrubs do not count as plantable.

    python -I -B c33_tree_points.py

The worksheet asks for OPEN soil or grass; the rules given to the AI judges also accepted natural ground with
trees or shrubs. The points below were looked at again (22 Dec): mostly trees or shrubs, no clear open patch for a new tree. J-0028 also has a narrow path and
small bare spots, so it is the least certain of the four.
"""

import csv
from pathlib import Path

TREES = ("J-0002", "J-0025", "J-0028", "J-0082")
with (Path(__file__).resolve().parent / "c33-points.csv").open(encoding="utf-8-sig", newline="") as f:
    points = [p for p in csv.DictReader(f) if p["ai_plantable"]]
sets = {"all judged": points, "cut by backend": [p for p in points if p["group_backend"] == "exclude"],
        "neutral in both rules": [p for p in points if p["group_backend"] == p["group_c23"] == "neutral"],
        "M405": [p for p in points if p["lu_code"] == "M405"], "U201": [p for p in points if p["lu_code"] == "U201"],
        "U501": [p for p in points if p["lu_code"] == "U501"]}
for name, sub in sets.items():
    hit = sum(p["judge_id"] in TREES for p in sub)
    yes, no = (sum(p["ai_plantable"] == v for p in sub) for v in ("ปลูกได้", "ปลูกไม่ได้"))
    n = len(sub)
    print(f"{name}: plantable {yes}/{n} ({100 * yes / n:.1f}%) -> {yes - hit}/{n} ({100 * (yes - hit) / n:.1f}%), "
          f"not plantable {no}/{n} ({100 * no / n:.1f}%) -> {no + hit}/{n} ({100 * (no + hit) / n:.1f}%)")
