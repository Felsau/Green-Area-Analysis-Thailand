"""C22 survey (read-only), modelled on c17-gadm-province-survey.py: can any ocha-cod-ab province stand in for
OCHA_PROVINCE in tests/test_ldd_policy_native.py without loosening a test?

For every ocha-cod-ab province of the asset the clone pins (f08e0a55...) whose bbox centre is west of 102 E (UTM 47,
the zone the test helpers use), OCHA_PROVINCE is set in memory only (the file is never edited) and the three tests
that use it are called directly with the module's own outline_of() and a fresh tmp_path each time. Also recorded:
how far the legacy_edge square of edge_cases() lies from the GADM outline the pre-v2 validator reads (it accepts
up to a 0.002 degree buffer) and from the OCHA outline.
Usage: python -I -B c22-ocha-province-survey.py <clone>\green-area-backend <out.jsonl>
"""
import json
import shutil
import sys
import tempfile
import traceback
from pathlib import Path

sys.dont_write_bytecode = True
sys.stdout.reconfigure(encoding='utf-8')
B = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2])
sys.path[:0] = [str(B), str(B / 'tests')]
import test_ldd_policy_native as t  # noqa: E402
from gis_worker import ldd_provider as ldd  # noqa: E402
from fiona.transform import transform_geom  # noqa: E402
from shapely.geometry import mapping, shape  # noqa: E402

TESTS = ('test_parcel_accepted_by_the_old_0002_degree_buffer_is_not_newly_rejected',
         'test_a_province_without_a_package_outline_is_labelled_ocha',
         'test_v1_rebuild_keeps_the_frozen_legacy_rules_for_existing_editions')
asset = ldd._asset(ldd.BOUNDARY_LDD_ASSET, ldd.BOUNDARY_LDD_SHA256)
base = {f['properties']['name']: f['geometry'] for f in ldd._asset('province_boundaries.json', ldd.BOUNDARY_SHA256)['features']}
bkk = t.outline_of(t.PROVINCE)


def short(exc):
    tb = traceback.extract_tb(exc.__traceback__)
    here = [f for f in tb if f.filename.endswith('test_ldd_policy_native.py')]
    where = f'line {here[-1].lineno}' if here else ''
    return f'{type(exc).__name__}: {str(exc).splitlines()[0][:120] if str(exc) else ""} ({where})'


with open(OUT, 'w', encoding='utf-8') as out:
    for f in asset['features']:
        p = f['properties']
        if p['source'] != 'ocha-cod-ab':
            continue
        minx, miny, maxx, maxy = shape(f['geometry']).bounds
        cx = (minx + maxx) / 2
        if cx >= 102:
            continue
        name = p['name']
        t.OCHA_PROVINCE = name                       # in memory only
        row = {'province': name, 'adm1_pcode': p['adm1_pcode'], 'bbox_centre_lon': round(cx, 4)}
        try:
            ocha = t.outline_of(name)
            edge = t.edge_cases(ocha)['legacy_edge']
            edge4326 = shape(transform_geom('EPSG:32647', 'EPSG:4326', mapping(edge)))
            gadm4326 = shape(base[name])
            row['edge_cases'] = 'found'
            row['legacy_edge_farthest_deg_from_gadm'] = round(max(gadm4326.distance(shape({'type': 'Point', 'coordinates': c}))
                                                                for c in edge4326.exterior.coords), 6)
            row['legacy_edge_inside_gadm_0002_buffer'] = bool(gadm4326.buffer(0.002).covers(edge4326))
            row['legacy_edge_distance_m_from_ocha'] = round(ocha['exact'].distance(edge), 1)
        except BaseException as exc:  # noqa: BLE001 - recorded, survey continues
            row['edge_cases'] = short(exc)
            ocha = None
        results = {}
        for test in TESTS:
            tmp = Path(tempfile.mkdtemp(prefix='c22s-'))
            try:
                fn = getattr(t, test)
                if ocha is None:
                    raise RuntimeError('no outline')
                args = {'tmp_path': tmp, 'ocha': ocha, 'bkk': bkk}
                fn(**{k: v for k, v in args.items() if k in fn.__code__.co_varnames[:fn.__code__.co_argcount]})
                results[test] = 'pass'
            except BaseException as exc:  # noqa: BLE001
                results[test] = short(exc)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        row['tests'] = results
        row['all_three_pass'] = all(v == 'pass' for v in results.values())
        print(json.dumps(row, ensure_ascii=False), file=out, flush=True)
        print(name, row.get('legacy_edge_inside_gadm_0002_buffer'), row['all_three_pass'], flush=True)
