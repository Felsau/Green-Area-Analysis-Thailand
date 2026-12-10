"""c31_clip_worldcover.py on a tiny synthetic tile: only pixels whose centre is inside the
province keep their class, everything else becomes 0."""

import json
import sys
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import c31_clip_worldcover as clip  # noqa: E402


def _tile(path: Path) -> None:
    # 3x3 degree tile N12E099 at 0.1 degree pixels (30 x 30), all tree cover (10).
    data = np.full((30, 30), 10, dtype=np.uint8)
    with rasterio.open(path, "w", driver="GTiff", height=30, width=30, count=1, dtype="uint8",
                       crs="EPSG:4326", transform=from_origin(99.0, 15.0, 0.1, 0.1)) as dst:
        dst.write(data, 1)


def test_clip_keeps_only_province(tmp_path):
    tiles = tmp_path / "tiles"
    tiles.mkdir()
    _tile(tiles / "ESA_WorldCover_10m_2021_v200_N12E099_Map.tif")
    # L-shaped province inside the tile (bbox 100.0-101.0 E, 13.0-14.0 N, top-right quarter cut
    # out). Its edges lie on pixel edges, so no pixel centre sits on the boundary.
    gj = {"type": "FeatureCollection", "features": [{
        "type": "Feature", "properties": {"name": "Test Province"},
        "geometry": {"type": "Polygon", "coordinates": [[[100.0, 13.0], [101.0, 13.0], [101.0, 13.5], [100.5, 13.5], [100.5, 14.0], [100.0, 14.0], [100.0, 13.0]]]},
    }]}
    gpath = tmp_path / "p.json"
    gpath.write_text(json.dumps(gj), encoding="utf-8")
    out = tmp_path / "clip.tif"

    assert clip.main(["--province", "Test Province", "--tiles-dir", str(tiles),
                      "--geojson", str(gpath), "--out", str(out)]) == 0

    with rasterio.open(out) as src:
        band = src.read(1)
        assert band.shape == (10, 10)
        assert src.nodata == 0
    # 10 x 10 grid minus a 5 x 5 quarter: 75 inside, 25 outside.
    assert int(np.count_nonzero(band == 10)) == 75
    assert int(np.count_nonzero(band == 0)) == 25


def test_missing_tile_is_an_error(tmp_path):
    gj = {"type": "FeatureCollection", "features": [{
        "type": "Feature", "properties": {"name": "X"},
        "geometry": {"type": "Polygon", "coordinates": [[[100.0, 13.0], [101.0, 13.0], [101.0, 14.0], [100.0, 13.0]]]},
    }]}
    gpath = tmp_path / "p.json"
    gpath.write_text(json.dumps(gj), encoding="utf-8")
    try:
        clip.main(["--province", "X", "--tiles-dir", str(tmp_path), "--geojson", str(gpath),
                   "--out", str(tmp_path / "o.tif")])
    except FileNotFoundError:
        return
    raise AssertionError("expected FileNotFoundError")
