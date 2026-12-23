"""How often the AI judges agree with the human judgement of the 93 C30 points, and with each other.

    python -I -B c33_calibrate.py <c30-judge.csv> [--show]
"""

import csv
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
TH = {"ปลูกได้": "yes", "ปลูกไม่ได้": "no", "ไม่แน่ใจ": "unsure"}
CENTRE = {"ground": "yes", "road": "no", "roof": "no", "water": "no", "crop": "unsure", "unclear": "unsure"}


def read(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


human = {"K" + r["judge_id"][1:]: (TH[r["plantable"].strip()], r["reason"]) for r in read(sys.argv[1])}
circle, centre = {}, {}
for r in read(HERE / "c33-ai-answers.csv"):
    circle.setdefault((r["judge"], r["round"], r["id"][0]), {})[r["id"]] = (r["answer"], r["reason"])
    if r["centre"]:
        centre.setdefault((r["judge"], r["id"][0]), {})[r["id"]] = (CENTRE[r["centre"]], r["reason"])


def compare(name, one, two, show=False):
    ids = sorted(set(one) & set(two))
    same = sum(one[i][0] == two[i][0] for i in ids)
    firm = [i for i in ids if "unsure" not in (one[i][0], two[i][0])]
    firm_same = sum(one[i][0] == two[i][0] for i in firm)
    share = [sum(one[i][0] == v for i in ids) / len(ids) * sum(two[i][0] == v for i in ids) / len(ids)
             for v in ("yes", "no", "unsure")]
    kappa = (same / len(ids) - sum(share)) / (1 - sum(share))
    print(f"{name}: same {same}/{len(ids)} ({100 * same / len(ids):.1f}%), kappa {kappa:.2f}, both certain "
          f"{firm_same}/{len(firm)} ({100 * firm_same / len(firm):.1f}%)")
    print("     ", ", ".join(f"{a}/{b} {n}" for (a, b), n in
                             sorted(Counter((one[i][0], two[i][0]) for i in ids).items())))
    if show:
        for i in ids:
            if one[i][0] != two[i][0]:
                print(f"      {i} {one[i][0]} | {two[i][0]} | {one[i][1]} | {two[i][1]}")


show = "--show" in sys.argv
print("C30 points, human first")
for j in "AB":
    for n in "12":
        compare(f"  judge {j} round {n}, whole circle", human, circle[j, n, "K"])
    compare(f"  judge {j} round 2, centre only", human, centre[j, "K"])
both = {i: v for i, v in circle["A", "2", "K"].items() if v[0] == circle["B", "2", "K"][i][0]}
compare("  points where A and B agree, whole circle", human, both)
bothc = {i: v for i, v in centre["A", "K"].items() if v[0] == centre["B", "K"][i][0]}
compare("  points where A and B agree, centre only", human, bothc)
print("Judge against judge")
compare("  A round 1 vs A round 2, C30", circle["A", "1", "K"], circle["A", "2", "K"])
compare("  A vs B, C30, whole circle", circle["A", "2", "K"], circle["B", "2", "K"])
compare("  A vs B, C33, whole circle", circle["A", "2", "J"], circle["B", "2", "J"], show)
compare("  A vs B, C33, centre only", centre["A", "J"], centre["B", "J"])
