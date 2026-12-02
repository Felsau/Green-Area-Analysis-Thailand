"""C23 round 2: parcels and rai per planting class (exclude/prefer/neutral/unknown), current vs proposed.

Usage:
  python -I -B c23_impact.py <gis_worker dir at 7501cc8> <c23-ldd-rules.csv> <out.csv> <province>=<package.zip> ...

- The land-use layer and the code field are chosen with the system's own functions
  (ldd_policy.select_land_use_layer, ldd_policy.resolve_profile -> role 'lu_code').
- Area is computed from each parcel geometry in the province's UTM CRS (ldd_policy.metric_crs: the source CRS
  when it is EPSG:32647/32648, otherwise zone 47 or 48 by the longitude of the layer's bounding-box centre),
  never from the area fields in the file. 1 rai = 1,600 m2.
- Codes are stripped and a '+' composite separator is read as '/' (as the validator does, warning
  COMPOSITE_PLUS_SEPARATOR). A code that is not a row of c23-ldd-rules.csv counts as 'unknown'.
- The recommendation system itself is not run.
"""
import csv
import io
import sys
import zipfile
from collections import defaultdict

import fiona
from fiona.transform import transform_geom
from shapely.geometry import shape

sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, sys.argv[1])
import ldd_policy  # noqa: E402

RAI_M2 = 1600.0
CLASSES = ('exclude', 'prefer', 'neutral', 'unknown')

raw = open(sys.argv[2], 'rb').read()
rules = {r['code']: r for r in csv.DictReader(io.StringIO(raw.decode('utf-8-sig'), newline=''))}


def norm(value):
    if value is None:
        return None
    return str(value).strip().replace('+', '/').upper()


rows = []
for arg in sys.argv[4:]:
    province, path = arg.split('=', 1)
    if path.lower().endswith('.zip'):
        with zipfile.ZipFile(path) as zf:
            members = [i.filename for i in zf.infolist() if not i.is_dir()]
        layer = ldd_policy.select_land_use_layer(members)
        dataset = f'zip://{path}!{layer}'
    else:  # a folder holding the layer extracted from the package (non-UTF-8 member names, see summary)
        layer = path.replace('\\', '/').rsplit('/', 1)[-1]
        dataset = path
    with fiona.open(dataset) as src:
        profile_id, roles = ldd_policy.resolve_profile(src.schema['properties'].keys())
        field = roles['lu_code']
        epsg = src.crs.to_epsg() if src.crs else None
        crs = f'EPSG:{epsg}' if epsg else (src.crs.to_wkt() if src.crs else None)
        minx, _, maxx, _ = src.bounds
        metric = ldd_policy.metric_crs(crs, (minx + maxx) / 2)
        stats = {k: defaultdict(lambda: [0, 0.0]) for k in ('current', 'proposed')}
        unknown_codes = defaultdict(int)
        n = 0
        for feat in src:
            n += 1
            geom = feat['geometry']
            if crs != metric:
                geom = transform_geom(crs, metric, geom)
            area = shape(geom).area if geom else 0.0
            code = norm(feat['properties'][field])
            rule = rules.get(code)
            if rule is None:
                unknown_codes[code] += 1
            for k in ('current', 'proposed'):
                cls = rule[k] if rule else 'unknown'
                stats[k][cls][0] += 1
                stats[k][cls][1] += area
    print(f'{province}: layer={layer} profile={profile_id} code_field={field} source_crs={crs} area_crs={metric} parcels={n}')
    if unknown_codes:
        print('  unknown codes:', dict(sorted(unknown_codes.items(), key=lambda kv: -kv[1])))
    for cls in CLASSES:
        c, p = stats['current'][cls], stats['proposed'][cls]
        rows.append([province, layer, field, metric, cls, c[0], f'{c[1] / RAI_M2:.2f}', p[0], f'{p[1] / RAI_M2:.2f}',
                     p[0] - c[0], f'{(p[1] - c[1]) / RAI_M2:.2f}'])

with open(sys.argv[3], 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh, lineterminator='\n')
    w.writerow(['province', 'layer', 'code_field', 'area_crs', 'class', 'current_parcels', 'current_rai',
                'proposed_parcels', 'proposed_rai', 'diff_parcels', 'diff_rai'])
    w.writerows(rows)
