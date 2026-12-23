"""Satellite view of every point in a judging list, with the date of the picture.

    python -I -B c33_images.py <judge csv> <folder for pictures> <dates csv> [--prefix J]

Source: Esri World Imagery (the same tiles as the website's satellite map). Left: 80 m across with
the 10 m circle. Right: 400 m across for context, same circle. The picture shows only the judge id,
never the LDD code or the group. Tiles are cached in <folder>/tiles and are not committed.
"""

import argparse
import csv
import io
import json
import math
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SERVICE = "https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer"
PANELS = ((80, 19), (400, 17))  # width in metres, tile zoom
SIZE = 480
CREDIT = "Esri, Vantor, Earthstar Geographics"


def fetch(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "map-viewer"}), timeout=30) as r:
                return r.read()
        except OSError:
            if attempt == 3:
                raise
            time.sleep(1 + attempt)


def available(z, x, y):
    """The service answers a missing tile with a grey placeholder, so ask the tile map first."""
    return json.loads(fetch(f"{SERVICE}/tilemap/{z}/{y}/{x}/1/1")).get("data") == [1]


def tile(cache, z, x, y):
    path = cache / f"{z}_{x}_{y}.jpg"
    if not path.exists():
        path.write_bytes(fetch(f"{SERVICE}/tile/{z}/{y}/{x}"))
    return Image.open(io.BytesIO(path.read_bytes())).convert("RGB")


def world_px(lat, lon, z):
    n = 256 * 2 ** z
    return (lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n


def panel(cache, lat, lon, width, z):
    while True:
        cx, cy = world_px(lat, lon, z)
        half = width / (156543.03392 * math.cos(math.radians(lat)) / 2 ** z) / 2
        x0, x1, y0, y1 = (int(v // 256) for v in (cx - half, cx + half, cy - half, cy + half))
        tiles = [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
        if z <= 17 or all(available(z, x, y) for x, y in tiles):
            break
        z -= 1
    canvas = Image.new("RGB", ((x1 - x0 + 1) * 256, (y1 - y0 + 1) * 256))
    for x, y in tiles:
        canvas.paste(tile(cache, z, x, y), ((x - x0) * 256, (y - y0) * 256))
    ox, oy = cx - x0 * 256, cy - y0 * 256
    view = canvas.resize((SIZE, SIZE), Image.LANCZOS, box=(ox - half, oy - half, ox + half, oy + half))
    r = 10 / width * SIZE
    c = SIZE / 2
    ImageDraw.Draw(view).ellipse((c - r, c - r, c + r, c + r), outline=(255, 255, 0), width=2)
    return view, z


def picture_date(lat, lon, z):
    d = 0.0005
    url = (f"{SERVICE}/identify?geometry={lon},{lat}&geometryType=esriGeometryPoint&sr=4326&layers=all:0"
           f"&tolerance=0&mapExtent={lon - d},{lat - d},{lon + d},{lat + d}&imageDisplay=400,400,96"
           "&returnGeometry=false&f=json")
    hits = [r["attributes"] for r in json.loads(fetch(url)).get("results", []) if r["layerId"] == 0]
    hits = [h for h in hits if int(h["MinMapLevel"]) <= z <= int(h["MaxMapLevel"])] or hits
    if not hits:
        return "", "", ""
    best = max(hits, key=lambda h: int(h["DrawOrder"]))
    raw = best["DATE (YYYYMMDD)"]
    iso = f"{raw[:4]}-{raw[4:6]}-{raw[6:]}" if raw.isdigit() and len(raw) == 8 else ""
    return iso, best["RESOLUTION (M)"], best["DESCRIPTION"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("judge", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("dates", type=Path)
    parser.add_argument("--prefix", default="J")
    args = parser.parse_args()
    cache = args.out / "tiles"
    cache.mkdir(parents=True, exist_ok=True)
    font = ImageFont.truetype("arial.ttf", 22)
    small = ImageFont.truetype("arial.ttf", 13)
    with args.judge.open(encoding="utf-8-sig", newline="") as f:
        points = list(csv.DictReader(f))

    def one(p):
        lat, lon = float(p["lat"]), float(p["lon"])
        jid = args.prefix + p["judge_id"][1:]
        views = [panel(cache, lat, lon, *spec) for spec in PANELS]
        sheet = Image.new("RGB", (SIZE * 2 + 6, SIZE + 30), "white")
        for i, (view, _) in enumerate(views):
            sheet.paste(view, (i * (SIZE + 6), 30))
        draw = ImageDraw.Draw(sheet)
        date, res, sensor = picture_date(lat, lon, views[0][1])
        draw.text((4, 3), jid, "black", font)
        draw.text((130, 8), f"left 80 m, right 400 m, circle radius 10 m   {date}   {CREDIT}", "black", small)
        sheet.save(args.out / f"{jid}.png")
        return [jid, date, res, sensor, views[0][1]]

    with ThreadPoolExecutor(10) as pool:
        rows = list(pool.map(one, points))
    with args.dates.open("w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([["judge_id", "image_date", "resolution_m", "sensor", "tile_zoom"], *rows])
    print(len(rows), "pictures; without a date:", [r[0] for r in rows if not r[1]])


if __name__ == "__main__":
    main()
