"""Step 2 prep: cut the WorldCover v200 tiles to one province before c31_ldd_breakdown.py.

c31_ldd_breakdown.py counts every class-10 pixel in the raster it is given, so the raster
must hold only the province. This script:
- reads the province polygon from the same GeoJSON as step 1 (properties["name"]),
- merges the downloaded 3x3 degree tiles over the province bounding box,
- sets every pixel whose centre is outside the province to 0 (no data),
- writes one compressed GeoTIFF (EPSG:4326, same 10 m grid as the tiles).

Usage:
  python -I c31_clip_worldcover.py --province "Si Sa Ket" --tiles-dir worldcover \
      --geojson ../c29/thailand_main.json --out worldcover/clip/Si_Sa_Ket.tif
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import geometry_mask
from rasterio.merge import merge
from shapely.geometry import shape


def province_geometry(geojson: Path, province: str):
    data = json.loads(geojson.read_text(encoding="utf-8"))
    hits = [f for f in data["features"] if (f.get("properties") or {}).get("name") == province]
    if len(hits) != 1:
        raise ValueError(f"expected 1 feature named {province!r}, found {len(hits)}")
    return shape(hits[0]["geometry"])


def tiles_for_bounds(tiles_dir: Path, bounds) -> list[Path]:
    minx, miny, maxx, maxy = bounds
    out = []
    for lat in range(int(np.floor(miny / 3) * 3), int(np.floor(maxy / 3) * 3) + 1, 3):
        for lon in range(int(np.floor(minx / 3) * 3), int(np.floor(maxx / 3) * 3) + 1, 3):
            name = f"ESA_WorldCover_10m_2021_v200_N{lat:02d}E{lon:03d}_Map.tif"
            p = tiles_dir / name
            if not p.exists():
                raise FileNotFoundError(f"missing tile {name}")
            out.append(p)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--province", required=True)
    ap.add_argument("--tiles-dir", type=Path, required=True)
    ap.add_argument("--geojson", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)

    geom = province_geometry(a.geojson, a.province)
    tiles = tiles_for_bounds(a.tiles_dir, geom.bounds)
    srcs = [rasterio.open(p) for p in tiles]
    try:
        mosaic, transform = merge(srcs, bounds=geom.bounds, nodata=0)
        profile = srcs[0].profile.copy()
    finally:
        for s in srcs:
            s.close()
    band = mosaic[0]
    outside = geometry_mask([geom.__geo_interface__], out_shape=band.shape, transform=transform,
                            all_touched=False, invert=False)
    band[outside] = 0
    profile.update(height=band.shape[0], width=band.shape[1], transform=transform, nodata=0,
                   compress="deflate", tiled=True, blockxsize=512, blockysize=512, count=1)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(a.out, "w", **profile) as dst:
        dst.write(band, 1)
    tree = int(np.count_nonzero(band == 10))
    inside = int(np.count_nonzero(~outside))
    print(f"{a.province}: tiles={len(tiles)} size={band.shape[1]}x{band.shape[0]} "
          f"inside_px={inside} tree_px={tree} -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
