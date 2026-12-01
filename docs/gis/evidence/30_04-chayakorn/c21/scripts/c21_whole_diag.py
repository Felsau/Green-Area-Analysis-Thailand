"""C21 diagnostic (not the C21 pass/fail result): assess the WHOLE province ZIP with the size limits raised, using the
same 7501cc8 validator, and compare its error counts and field mapping with the sum over the per-district ZIPs in
c21-validate-<province>.csv. Purpose: show whether the district failures come from the data/boundary or from splitting.
Limits are raised only here (bounded, because the byte limits are also read() sizes), as in C22 c22_verify_assess.py.
Usage: python -I -B c21_whole_diag.py <worktree-7501cc8> <province EN> <province.zip> <data_year_ce> <c21-validate.csv>
"""
import collections
import csv
import hashlib
import io
import json
import sys
import tempfile
import zipfile
from pathlib import Path

wt, province, src_zip, year, vcsv = sys.argv[1], sys.argv[2], Path(sys.argv[3]), int(sys.argv[4]), Path(sys.argv[5])
sys.path.insert(0, str(Path(wt) / 'green-area-backend'))
from gis_worker import ldd_provider as ldd  # noqa: E402

RAISED = {'MAX_ZIP_BYTES': 2 * 1024 ** 3, 'MAX_EXPANDED_BYTES': 2 * 1024 ** 3, 'MAX_MEMBER_BYTES': 2 * 1024 ** 3,
          'MAX_FEATURES': 10 ** 7, 'MAX_COORDINATES': 10 ** 9}
for k, v in RAISED.items():
    setattr(ldd, k, v)

zb = src_zip.read_bytes()
sha = hashlib.sha256(zb).hexdigest()
with zipfile.ZipFile(io.BytesIO(zb)) as z:   # CRS from the LU_ layer's .prj, as c21_validate.py does
    prj = [i for i in z.namelist() if i.lower().endswith('.prj') and Path(i).name.lower().startswith('lu_')]
    t = z.read(prj[0]).decode('ascii', 'replace').replace(' ', '').upper()
crs = 'EPSG:32647' if '47N' in t else ('EPSG:32648' if '48N' in t else None)
with tempfile.TemporaryDirectory() as d:
    (Path(d) / (sha + '.zip')).write_bytes(zb)
    req = {'upload_id': '33333333-3333-4333-8333-333333333333',
           'manifest': {'schema_version': 1, 'provider': 'real', 'sha256': sha, 'byte_size': len(zb),
                        'provenance': 'local-ldd-upload-v1', 'crs': crs, 'data_kind': 'polygon',
                        'attributes': list(ldd.REQUIRED_FIELDS)},
           'input_hash': 'a' * 64, 'input_revision': 1, 'attempt_number': 1, 'province': province,
           'data_year': year, 'encoding': 'auto'}
    ldd.check_request(req)
    report, details = ldd.assess(req, storage_root=Path(d))
whole_err = {e['code']: e['count'] for e in report.get('errors', [])}
whole_map = (details or {}).get('field_mapping')

rows = list(csv.DictReader(open(vcsv, encoding='utf-8-sig')))
summed = collections.Counter()
for r in rows:
    for code, n in json.loads(r['errors'] or '{}').items():
        summed[code] += n
maps = collections.Counter(r['field_mapping'] for r in rows)
print(json.dumps({'province': province, 'diagnostic': 'limits raised', 'crs_sent': crs, 'whole_valid': report.get('valid'),
                  'whole_error_code': report.get('error_code'), 'whole_errors': whole_err,
                  'sum_of_district_errors': dict(summed),
                  'whole_field_mapping': whole_map,
                  'district_mappings': {m: n for m, n in maps.items()},
                  'districts_mapping_equal_whole': sum(n for m, n in maps.items() if m and json.loads(m) == whole_map)},
                 ensure_ascii=False))
