"""Tables of what the two rules do to the C33 points (before any satellite judging).

    python -I -B c33_rule_tables.py     -> c33-rule-tables.csv, c33-codes.csv
"""

import csv
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
GROUPS = ("exclude", "prefer", "neutral", "no_parcel")


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(name, header, rows):
    with (HERE / name).open("w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([header, *rows])


def share(n, total):
    return f"{n}/{total} ({100 * n / total:.1f}%)" if total else "0/0"


points = read(HERE / "c33-points.csv")
names = {r["code"].upper(): r["name_th"] for r in read(HERE / "ref" / "c23-ldd-rules.csv")}
provinces = list(dict.fromkeys(p["province"] for p in points))

rows = []
for province in ["ALL", *provinces]:
    for level in ("all", "province", "district"):
        sub = [p for p in points if province in ("ALL", p["province"])
               and (level == "all" or level in p["levels"].split(";"))]
        for rule, column in (("backend", "group_backend"), ("c23", "group_c23")):
            n = Counter(p[column] for p in sub)
            rows.append([province, level, rule, len(sub), *(share(n[g], len(sub)) for g in GROUPS)])
write("c33-rule-tables.csv", ["province", "level", "rule", "points", *GROUPS], rows)
for r in rows:
    print(" | ".join(map(str, r)))

by_code = defaultdict(list)
for p in points:
    by_code[p["lu_code"]].append(p)
code_rows = []
for code, ps in sorted(by_code.items(), key=lambda kv: (-len(kv[1]), kv[0])):
    n = Counter(p["province"] for p in ps)
    name = " / ".join(names.get(c, "?") for c in code.upper().split("/")) if code else ""
    code_rows.append([code or "(no parcel)", name, len(ps), *(n[v] for v in provinces), ps[0]["group_backend"],
                      ps[0]["group_c23"], "yes" if ps[0]["group_backend"] != ps[0]["group_c23"] else "",
                      ps[0]["c23_missing_codes"]])
write("c33-codes.csv", ["lu_code", "name_th", "points", *provinces, "group_backend", "group_c23",
                        "rules_differ", "not_in_c23"], code_rows)
print()
for r in code_rows:
    print(" | ".join(map(str, r)))
