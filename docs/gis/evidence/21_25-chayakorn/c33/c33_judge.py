"""C33 step 4: blind judging set, selected and shuffled by the unchanged C30 code (seed 6).

    python -I -B c33_judge.py --c30-dir <c30 scripts>

Every point excluded or preferred by either rule, every point without a parcel, and 20 neutral
points per province. Refuses to overwrite a judging file that already exists.
"""

import argparse
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("--c30-dir", type=Path, required=True)
args = parser.parse_args()
judge_csv, kml = HERE / "c33-judge.csv", HERE / "c33-judge.kml"
if judge_csv.exists():
    raise SystemExit("c33-judge.csv exists; it may hold judgements, so it is not overwritten")

spec = importlib.util.spec_from_file_location("c30_judge", args.c30_dir / "c30_judge.py")
c30_judge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c30_judge)
rows, _ = c30_judge.build_judge_set(HERE / "c33-points.csv", judge_csv, kml, HERE / "c33-judge-key.csv",
                                    seed=6, neutral_per_province=20)
kml.write_text(kml.read_text(encoding="utf-8").replace("<name>c30-judge</name>", "<name>c33-judge</name>"),
               encoding="utf-8", newline="\n")
print(f"{len(rows)} points to judge")
