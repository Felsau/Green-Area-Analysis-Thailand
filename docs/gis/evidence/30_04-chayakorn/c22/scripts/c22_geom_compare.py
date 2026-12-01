"""Compare two province boundary assets feature by feature, geometrically.

For each of the 77 provinces: byte equality of the serialized feature, number of coordinates that differ, the largest
coordinate difference in degrees and in metres (both points projected to the province UTM zone, ldd_policy.metric_crs
rule), and the symmetric-difference area in m2 measured in that UTM zone.
Usage: python -I -B c22_geom_compare.py <clone> <expected.json> <actual.json> <out.csv>
"""
import csv
import json
import sys
from pathlib import Path

clone = Path(sys.argv[1])
sys.path.insert(0, str(clone / 'green-area-backend'))
from fiona.transform import transform_geom, transform  # noqa: E402
from shapely.geometry import shape  # noqa: E402
from gis_worker import ldd_policy as policy  # noqa: E402


def ser(o):
    return json.dumps(o, ensure_ascii=True, separators=(',', ':'), sort_keys=True)


def flat(c):
    if isinstance(c[0], (int, float)):
        return [tuple(c)]
    return [p for x in c for p in flat(x)]


exp = json.load(open(sys.argv[2], encoding='ascii'))
act = json.load(open(sys.argv[3], encoding='ascii'))
rows = []
for fe, fa in zip(exp['features'], act['features']):
    name = fe['properties']['name']
    assert name == fa['properties']['name']
    ge, ga = shape(fe['geometry']), shape(fa['geometry'])
    utm = policy.metric_crs('EPSG:4326', ge.centroid.x)
    pe, pa = flat(fe['geometry']['coordinates']), flat(fa['geometry']['coordinates'])
    diffs = [(a, b) for a, b in zip(pe, pa) if a != b]
    max_deg = max((max(abs(a[0] - b[0]), abs(a[1] - b[1])) for a, b in diffs), default=0.0)
    max_m = 0.0
    if diffs:
        xs, ys = transform('EPSG:4326', utm, [p[0] for a, b in diffs for p in (a, b)], [p[1] for a, b in diffs for p in (a, b)])
        for i in range(0, len(xs), 2):
            max_m = max(max_m, ((xs[i] - xs[i + 1]) ** 2 + (ys[i] - ys[i + 1]) ** 2) ** 0.5)
    me = shape(transform_geom('EPSG:4326', utm, fe['geometry']))
    ma = shape(transform_geom('EPSG:4326', utm, fa['geometry']))
    rows.append({'province': name, 'source': fa['properties']['source'], 'utm': utm,
                 'bytes_identical': ser(fe) == ser(fa), 'coords': len(pe), 'coords_actual': len(pa),
                 'coords_differing': len(diffs), 'max_diff_deg': f'{max_deg:.10f}', 'max_diff_m': f'{max_m:.6f}',
                 'symdiff_area_m2': f'{me.symmetric_difference(ma).area:.6f}', 'area_m2': f'{me.area:.3f}',
                 'valid_expected': ge.is_valid, 'valid_actual': ga.is_valid,
                 'geom_equals': bool(me.equals(ma))})
with open(sys.argv[4], 'w', encoding='utf-8', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
d = [r for r in rows if not r['bytes_identical']]
print('features', len(rows), 'bytes identical', len(rows) - len(d), 'different', len(d))
print('coordinates differing total', sum(r['coords_differing'] for r in rows))
print('max diff deg', max((float(r['max_diff_deg']) for r in rows), default=0), 'max diff m', max((float(r['max_diff_m']) for r in rows), default=0))
print('max symdiff m2', max(float(r['symdiff_area_m2']) for r in rows), '| geom_equals false:', [r['province'] for r in rows if not r['geom_equals']])
for r in d:
    print(f"  {r['province']}: coords_differing {r['coords_differing']} max {r['max_diff_deg']} deg = {r['max_diff_m']} m symdiff {r['symdiff_area_m2']} m2")
