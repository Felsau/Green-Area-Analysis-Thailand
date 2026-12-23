"""Join the AI judgements (preliminary) with the answer key and write the result tables.

    python -I -B c33_results.py
    -> c33-points.csv (ai_* columns), c33-summary-tables.csv, c33-code-results.csv, c33-key-numbers.csv

In c33-points.csv the columns judged, plantable, image_date_iso, image_date_raw, date_note and reason
belong to a person. This script never writes them and stops if they hold something it did not expect.
c33-judge.csv is the blank form for a person and is only read here.

Final AI answer of a point = the answer both AI judges gave; where they differ, c33-arbitration.csv.
Centre check = the surface at the exact point; "unsure" where the two judges differ.
"""

import csv
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
TH = {"yes": "ปลูกได้", "no": "ปลูกไม่ได้", "unsure": "ไม่แน่ใจ"}
CENTRE = {"ground": "yes", "road": "no", "roof": "no", "water": "no", "crop": "unsure", "unclear": "unsure"}
GROUPS = ("exclude", "prefer", "neutral", "no_parcel")
HUMAN = ["plantable", "image_date_iso", "image_date_raw", "date_note", "reason"]
EXTRA = ["ai_plantable", "ai_reason", "ai_image_date", "ai_a", "ai_b", "ai_decided_by", "ai_centre_a",
         "ai_centre_b", "ai_centre_answer"]


def read(name):
    with (HERE / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(name, header, rows):
    with (HERE / name).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def share(n, total):
    return f"{n}/{total} ({100 * n / total:.1f}%)" if total else "0/0"


ai = {(r["judge"], r["id"]): r for r in read("c33-ai-answers.csv") if r["round"] == "2"}
ruled = {r["judge_id"]: r for r in read("c33-arbitration.csv")}
dates = {r["judge_id"]: r["image_date"] for r in read("c33-image-dates.csv")}
judge, key, points = read("c33-judge.csv"), read("c33-judge-key.csv"), read("c33-points.csv")

final = {}
for row in judge:
    jid = row["judge_id"]
    a, b = ai["A", jid], ai["B", jid]
    if (a["answer"] != b["answer"]) != (jid in ruled):
        raise SystemExit(f"{jid}: arbitration does not match the disagreements")
    answer, by, reason = ((ruled[jid]["answer"], "arbitration", ruled[jid]["reason"]) if jid in ruled
                          else (a["answer"], "both", b["reason"]))
    ca, cb = CENTRE[a["centre"]], CENTRE[b["centre"]]
    final[jid] = {"answer": answer, "ai_plantable": TH[answer], "ai_reason": reason, "ai_image_date": dates[jid],
                  "ai_a": a["answer"], "ai_b": b["answer"], "ai_decided_by": by, "ai_centre_a": a["centre"],
                  "ai_centre_b": b["centre"], "ai_centre_answer": ca if ca == cb else "unsure"}
if len(final) != len(key):
    raise SystemExit("judged points and key differ")

by_point = {k["point_id"]: k for k in key}
old = ("ai_a", "ai_b", "decided_by", "centre_a", "centre_b", "centre_answer")  # names used before 22 Dec evening
header = [c for c in points[0] if c not in EXTRA and c not in old] + EXTRA
for p in points:
    if p["judged"] not in ("yes", "no") or (p["judged"] == "no") != (not any(p[c] for c in HUMAN)):
        raise SystemExit(f"{p['point_id']}: judged and the columns for a person do not match")
    k = by_point.get(p["point_id"])
    p.update(dict.fromkeys(EXTRA, ""))
    if k is None:
        continue
    if any(k[c] != p[c] for c in ("lat", "lon", "lu_code", "group_backend", "group_c23")):
        raise SystemExit(f"key and points disagree on {p['point_id']}")
    f = final[k["judge_id"]]
    p.update(judge_id=k["judge_id"], **{c: f[c] for c in EXTRA})
write("c33-points.csv", header, [[p[c] for c in header] for p in points])

judged = [p for p in points if p["ai_plantable"]]
back = {v: k for k, v in TH.items()}
WAYS = {"circle": lambda p: back[p["ai_plantable"]], "centre": lambda p: p["ai_centre_answer"]}
rows = []
for province in ["ALL", *dict.fromkeys(p["province"] for p in points)]:
    for rule in ("backend", "c23"):
        for group in GROUPS:
            sub = [p for p in judged if province in ("ALL", p["province"]) and p["group_" + rule] == group]
            total = sum(province in ("ALL", p["province"]) and p["group_" + rule] == group for p in points)
            for way, get in WAYS.items():
                n = Counter(map(get, sub))
                rows.append([province, rule, group, way, total, len(sub), *(share(n[v], len(sub)) for v in TH)])
head = ["province", "rule", "group", "basis", "points", "ai_judged", "ai_plantable", "ai_not_plantable", "ai_unsure"]
write("c33-summary-tables.csv", head, rows)
print(" | ".join(head))
for r in rows:
    print(" | ".join(map(str, r)))

names = {r["lu_code"]: r["name_th"] for r in read("c33-codes.csv")}
codes = []
for code, count in Counter(p["lu_code"] for p in points).most_common():
    sub = [p for p in judged if p["lu_code"] == code]
    one = next(p for p in points if p["lu_code"] == code)
    n, c = (Counter(map(WAYS[w], sub)) for w in ("circle", "centre"))
    codes.append([code or "(no parcel)", names[code or "(no parcel)"], one["group_backend"], one["group_c23"], count,
                  len(sub), *(n[v] for v in TH), *(c[v] for v in TH), "too few" if len(sub) < 5 else ""])
head = ["lu_code", "name_th", "group_backend", "group_c23", "points", "ai_judged", "ai_plantable",
        "ai_not_plantable", "ai_unsure", "ai_centre_plantable", "ai_centre_not_plantable", "ai_centre_unsure", "note"]
write("c33-code-results.csv", head, codes)
print("\n" + " | ".join(head))
for r in codes:
    print(" | ".join(map(str, r)))
print("\nall:", Counter(map(WAYS["circle"], judged)), "centre:", Counter(map(WAYS["centre"], judged)))
print("cut by backend, province-level points:", Counter(WAYS["circle"](p) for p in judged
      if p["group_backend"] == "exclude" and "province" in p["levels"].split(";")))

# numbers quoted in c33-summary.md that are not in the two tables above
facts = []


def fact(name, sub):
    n = Counter(map(WAYS["circle"], sub))
    facts.append([name, len(sub), *(share(n[v], len(sub)) for v in TH)])


provinces = list(dict.fromkeys(p["province"] for p in points))
both_neutral = [p for p in judged if p["group_backend"] == p["group_c23"] == "neutral"]
cut = [p for p in judged if p["group_backend"] == "exclude"]
fact("neutral in both rules, random sample", both_neutral)
for v in provinces:
    fact("neutral in both rules, random sample, " + v, [p for p in both_neutral if p["province"] == v])
for level in ("province", "district"):
    fact(f"cut by backend, {level} level", [p for p in cut if level in p["levels"].split(";")])
for code in ("U502", "U501", "U201", "M405", "M303", "A200"):
    for v in provinces:
        fact(f"{code}, {v}", [p for p in judged if p["lu_code"] == code and p["province"] == v])
fact("cut by backend, both AI judges agreed", [p for p in cut if p["ai_decided_by"] == "both"])
write("c33-key-numbers.csv", ["what", "ai_judged", "ai_plantable", "ai_not_plantable", "ai_unsure"], facts)
print()
for r in facts:
    print(" | ".join(map(str, r)))
print("judged by a person:", sum(p["judged"] == "yes" for p in points), "of", len(judged))
print("decided by:", Counter(p["ai_decided_by"] for p in judged),
      "picture year:", sorted(Counter(p["ai_image_date"][:4] for p in judged).items()))
