"""Blind set of 40 points for a person to judge, drawn from the 190 points the AI judged (seed 6).

    python -I -B c33_human_set.py --c30-dir <c30 scripts>
    -> c33-human-judge.csv  id, coordinates and empty columns
       c33-human-judge.kml  pin and 10 m circle per point, drawn by the unchanged C30 code
       c33-human-key.csv    answer key: do not open before all 40 points are judged

The 12 points whose pictures and AI answer were already shown to the person are left out.
Groups are drawn in the order of GROUPS from pools sorted by point_id with one random.Random(6);
the 40 points are then shuffled with the same generator and get new ids H-0001 to H-0040.
Refuses to overwrite a judging file that already exists. Prints counts only, never which point is in which group.
"""

import argparse
import csv
import importlib.util
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 6
SHOWN = {"J-0001", "J-0004", "J-0015", "J-0030", "J-0038", "J-0048",
         "J-0062", "J-0084", "J-0099", "J-0108", "J-0119", "J-0161"}
YES, NO = "ปลูกได้", "ปลูกไม่ได้"


def cut(p):
    return p["group_backend"] == "exclude"


GROUPS = [
    ("cut by backend, AI plantable", 15, lambda p: cut(p) and p["ai_plantable"] == YES),
    ("cut by backend, AI not plantable", 10, lambda p: cut(p) and p["ai_plantable"] == NO),
    ("neutral in both rules, AI not plantable", 8,
     lambda p: p["group_backend"] == p["group_c23"] == "neutral" and p["ai_plantable"] == NO),
    ("other points, AI plantable", 7, lambda p: not cut(p) and p["ai_plantable"] == YES),
]
KEY = ["judge_id", "point_id", "province", "levels", "district", "lu_code", "group_backend", "group_c23",
       "ai_plantable", "ai_decided_by", "ai_centre_answer", "ai_reason", "ai_image_date"]

parser = argparse.ArgumentParser()
parser.add_argument("--c30-dir", type=Path, required=True)
args = parser.parse_args()
form, kml, key = (HERE / f"c33-human-{n}" for n in ("judge.csv", "judge.kml", "key.csv"))
if form.exists():
    raise SystemExit("c33-human-judge.csv exists; it may hold judgements, so it is not overwritten")

with (HERE / "c33-points.csv").open(encoding="utf-8-sig", newline="") as f:
    judged = sorted((p for p in csv.DictReader(f) if p["ai_plantable"]), key=lambda p: p["point_id"])
if len(judged) != 190 or not SHOWN <= {p["judge_id"] for p in judged}:
    raise SystemExit("expected 190 judged points that include the 12 shown ones")
rng, picked = random.Random(SEED), []
for name, count, test in GROUPS:
    pool = [p for p in judged if test(p) and p["judge_id"] not in SHOWN]
    picked += [(name, p) for p in rng.sample(pool, count)]
    print(f"{name}: {count} of {len(pool)}")
rng.shuffle(picked)
rows = [(f"H-{i:04d}", name, p) for i, (name, p) in enumerate(picked, 1)]
if len({p["point_id"] for _, _, p in rows}) != 40:
    raise SystemExit("a point was drawn twice")

with form.open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["human_id", "lat", "lon", "plantable", "image_date", "reason"])
    w.writerows([h, p["lat"], p["lon"], "", "", ""] for h, _, p in rows)
with key.open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["human_id", "drawn_from", "lat", "lon", *KEY])
    w.writerows([h, name, p["lat"], p["lon"], *(p[c] for c in KEY)] for h, name, p in rows)

spec = importlib.util.spec_from_file_location("c30_judge", args.c30_dir / "c30_judge.py")
c30_judge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c30_judge)
c30_judge._write_judge_kml([{"judge_id": h, "lat": p["lat"], "lon": p["lon"]} for h, _, p in rows], kml)
kml.write_text(kml.read_text(encoding="utf-8").replace("<name>c30-judge</name>", "<name>c33-human-judge</name>"),
               encoding="utf-8", newline="\n")
print(len(rows), "points written")
