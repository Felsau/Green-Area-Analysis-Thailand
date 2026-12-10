"""C29 step 3 tree proxy on Earth Engine for 4 provinces (getInfo/reduceRegion only, no export).

(ก) access_300m: `_compute_access_300m` copied unchanged from
    green-area-backend/routers/maps/analysis/access.py on origin/main (2f96884), with its constants
    and helpers (canopy.WORLDCOVER_ASSET / ESA_TREE_COVER_CLASS, gee_utils.worldpop_pop_collection,
    dependencies.WORLDPOP_YEAR = 2020). Province geometry = properties['name'] of thailand.json,
    as dependencies._load_province_geometries does. The system's Bangkok value is 82.5%.

(ข) tree cells, same rule as the parks: WorldCover v200 class 10 (10 m) reduced onto the WorldPop
    100 m grid with reduceResolution(max) (a cell counts as tree if any 10 m pixel in it is tree).
    A WorldPop pixel is within when its centre is <= 300 m from the edge of a tree cell, like the
    parks rule (pixel centre within 300 m of the park polygon). On the aligned grid this is exact
    with a fixed kernel: offset (i, j) cells is kept when
    max(0, |i|*sx - sx/2)^2 + max(0, |j|*sy - sy/2)^2 <= 300^2, sx/sy = cell size in metres at the
    province centroid latitude. within = convolve(tree, kernel) > 0. Population sum over the
    province with reduceRegion (scale = WorldPop native, bestEffort False).

Usage: python -I c29_gee.py --project <your EE project> [--provinces ...] [--out out/c29-gee-results.csv]
Prints one line per request with its elapsed time; never prints credentials.
"""
import argparse
import csv
import json
import math
import sys
import time
from pathlib import Path

import ee

HERE = Path(__file__).resolve().parent
PROVINCES = ['Bangkok Metropolis', 'Nakhon Ratchasima', 'Chiang Mai', 'Ranong']
SYSTEM_BKK_PCT = 82.5

# --- copied unchanged from origin/main (canopy.py, dependencies.py, access.py) ---
WORLDCOVER_ASSET = 'ESA/WorldCover/v200'
ESA_TREE_COVER_CLASS = 10
WORLDPOP_YEAR = 2020
ACCESS_DISTANCE_M = 300.0
DT_SCALE_M = 100.0
DT_NEIGHBORHOOD_PX = 8


def worldpop_pop_collection(year: int):
    return (ee.ImageCollection('WorldPop/GP/100m/pop')
            .filter(ee.Filter.eq('country', 'THA'))
            .filter(ee.Filter.eq('year', year)))


def _compute_access_300m(geom: ee.Geometry) -> dict:
    """คำนวณ population_total / population_within / pct_within ในรัศมี ACCESS_DISTANCE_M"""
    wc = ee.ImageCollection(WORLDCOVER_ASSET).first().clip(geom)
    proj = wc.projection().atScale(DT_SCALE_M)
    tree = wc.eq(ESA_TREE_COVER_CLASS).reproject(proj)  # 1 = ต้นไม้, 0 = ไม่มี
    dist_m = (tree.fastDistanceTransform(DT_NEIGHBORHOOD_PX).sqrt()
              .multiply(DT_SCALE_M))
    dist_m = dist_m.unmask(ACCESS_DISTANCE_M + 1)
    within = dist_m.lte(ACCESS_DISTANCE_M)  # pixel บนต้นไม้เอง = ระยะ 0 = within อยู่แล้ว

    pop_col = worldpop_pop_collection(WORLDPOP_YEAR)
    if pop_col.size().getInfo() == 0:
        raise RuntimeError('worldpop unavailable')  # backend raises worldpop_unavailable_error
    pop = ee.Image(pop_col.first()).select('population')

    sums = (pop.rename('total').addBands(pop.updateMask(within).rename('within'))
            .reduceRegion(reducer=ee.Reducer.sum(), geometry=geom, scale=100,
                          maxPixels=1e10, bestEffort=True).getInfo())
    total = sums.get('total') or 0
    within_pop = sums.get('within') or 0
    pct = round(within_pop / total * 100, 1) if total > 0 else None

    return {
        "distance_m": ACCESS_DISTANCE_M,
        "worldpop_year": WORLDPOP_YEAR,
        "population_total": int(round(total)),
        "population_within": int(round(within_pop)),
        "pct_within": pct,
    }
# --- end of copied code ---


def edge_kernel(sx: float, sy: float, dist: float = ACCESS_DISTANCE_M):
    """0/1 weights: offsets whose tree cell edge is within dist of the centre cell's centre."""
    n = int(math.ceil(dist / min(sx, sy) + 0.5))
    rows = []
    for j in range(-n, n + 1):
        row = []
        for i in range(-n, n + 1):
            dx = max(0.0, abs(i) * sx - sx / 2)
            dy = max(0.0, abs(j) * sy - sy / 2)
            row.append(1 if dx * dx + dy * dy <= dist * dist else 0)
        rows.append(row)
    return rows


def tree_cells_access(geom: ee.Geometry, centroid_lat: float) -> dict:
    pop = ee.Image(worldpop_pop_collection(WORLDPOP_YEAR).first()).select('population')
    pproj = pop.projection()
    deg = 0.0008333333333333  # WorldPop 3 arc-second grid; checked against pproj below
    sy = deg * 111320.0
    sx = deg * 111320.0 * math.cos(math.radians(centroid_lat))
    weights = edge_kernel(sx, sy)
    kernel = ee.Kernel.fixed(len(weights[0]), len(weights), weights, -1, -1, False)
    tree10 = ee.ImageCollection(WORLDCOVER_ASSET).first().eq(ESA_TREE_COVER_CLASS)
    tree100 = (tree10.reduceResolution(reducer=ee.Reducer.max(), maxPixels=1024)
               .reproject(pproj))
    within = tree100.unmask(0).convolve(kernel).gt(0).reproject(pproj)
    sums = (pop.rename('total').addBands(pop.updateMask(within).rename('within'))
            .addBands(tree100.rename('tree_cells'))
            .reduceRegion(reducer=ee.Reducer.sum(), geometry=geom, crs=pproj,
                          maxPixels=1e10, bestEffort=False).getInfo())
    total = sums.get('total') or 0
    within_pop = sums.get('within') or 0
    return {'population_total': int(round(total)), 'population_within': int(round(within_pop)),
            'pct_within': round(within_pop / total * 100, 1) if total > 0 else None,
            'tree_cells': int(round(sums.get('tree_cells') or 0)),
            'cell_m': f'{sx:.1f}x{sy:.1f}', 'kernel_cells': sum(map(sum, weights)),
            'kernel_size': len(weights)}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--project', required=True)
    ap.add_argument('--boundary', default=str(HERE / 'thailand_main.json'))
    ap.add_argument('--provinces', nargs='+', default=PROVINCES)
    ap.add_argument('--out', default=str(HERE / 'out/c29-gee-results.csv'))
    args = ap.parse_args()
    ee.Initialize(project=args.project)
    data = json.load(open(args.boundary, encoding='utf-8'))
    geoms = {f['properties']['name']: f['geometry'] for f in data['features']}
    pop = ee.Image(worldpop_pop_collection(WORLDPOP_YEAR).first()).select('population')
    t = time.time(); nominal = pop.projection().nominalScale().getInfo()
    print(f'request worldpop_projection nominal_scale_m={nominal:.2f} elapsed={time.time()-t:.1f}s', flush=True)
    rows, requests = [], 1
    for name in args.provinces:
        geom = ee.Geometry(geoms[name])
        t = time.time(); a = _compute_access_300m(geom); requests += 2  # size().getInfo + reduceRegion
        ta = time.time() - t
        print(f'request A {ascii(name)} pct={a["pct_within"]} {a["population_within"]}/{a["population_total"]} elapsed={ta:.1f}s', flush=True)
        lat = ee.Geometry(geoms[name]).centroid(1).coordinates().get(1)
        t = time.time(); lat = float(ee.Number(lat).getInfo()); requests += 1
        b = tree_cells_access(geom, lat); requests += 1
        tb = time.time() - t
        print(f'request B {ascii(name)} pct={b["pct_within"]} {b["population_within"]}/{b["population_total"]} kernel={b["kernel_size"]}x{b["kernel_size"]} cells={b["kernel_cells"]} elapsed={tb:.1f}s', flush=True)
        rows.append({'province': name,
                     'a_population_total': a['population_total'], 'a_population_within': a['population_within'],
                     'a_pct_within': a['pct_within'],
                     'a_system_pct': SYSTEM_BKK_PCT if name == 'Bangkok Metropolis' else '',
                     'a_diff_points': round(a['pct_within'] - SYSTEM_BKK_PCT, 1) if name == 'Bangkok Metropolis' else '',
                     'a_seconds': round(ta, 1),
                     'b_population_total': b['population_total'], 'b_population_within': b['population_within'],
                     'b_pct_within': b['pct_within'], 'b_tree_cells': b['tree_cells'], 'b_cell_m': b['cell_m'],
                     'b_kernel_cells': b['kernel_cells'], 'b_seconds': round(tb, 1)})
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f'getInfo requests={requests} out={args.out}', flush=True)


if __name__ == '__main__':
    sys.exit(main())
