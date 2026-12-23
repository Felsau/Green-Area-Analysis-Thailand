"""Save the pictures of the points the AI judged not plantable as JPEG and list their SHA256.

    python -I -B c33_screens.py <folder made by c33_images.py> <output folder outside the evidence>   (needs Pillow)

The pictures are Esri World Imagery and must not be committed; only c33-screens-sha256.txt stays here.
"""

import csv
import hashlib
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
out = Path(sys.argv[2]).resolve()
if HERE == out or HERE in out.parents:
    raise SystemExit("the pictures must stay outside the evidence folder")
out.mkdir(exist_ok=True)
with (HERE / "c33-points.csv").open(encoding="utf-8-sig", newline="") as f:
    ids = sorted(r["judge_id"] for r in csv.DictReader(f) if r["ai_plantable"] == "ปลูกไม่ได้")
lines = []
for jid in ids:
    target = out / f"{jid.lower()}.jpg"
    Image.open(Path(sys.argv[1]) / f"{jid}.png").convert("RGB").save(target, quality=82)
    lines.append(f"{hashlib.sha256(target.read_bytes()).hexdigest()}  {target.name}\n")
(HERE / "c33-screens-sha256.txt").write_text("".join(lines), encoding="utf-8", newline="\n")
print(len(ids), "pictures", sum(p.stat().st_size for p in out.glob("*.jpg")) // 1024, "KB")
