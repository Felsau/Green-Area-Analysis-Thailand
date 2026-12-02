"""C21 round 2 (item d/e): province-wide share of parcel area outside the province outline.

  per-file : sum(outside_area_m2) / sum(total_area_m2) over every file the split produces for the province, each
             assessed by the system validator with its own limits (NOT raised). The file set is the per-district
             ZIPs that are within the limits plus, for a district that is not, its per-tambon ZIPs.
  whole    : the whole-province ZIP assessed once with the size limits raised (diagnostic only, as in
             c21_whole_diag.py; limits are raised in this evidence script, never in the system).
Validator: gis_worker.ldd_provider.assess imported from a detached worktree (7501cc8 or 41ed1af); nothing there is edited.
Usage: python -I -B c21_ratio.py <worktree> <commit label> <province EN> <province.zip> <split outdir> <data_year_ce> <out.csv>
Appends rows to <out.csv> (writes the header if the file is new).
"""
import csv
import hashlib
import io
import json
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

wt, commit, province, src_zip, outdir, year, out_csv = (sys.argv[1], sys.argv[2], sys.argv[3], Path(sys.argv[4]),
                                                        Path(sys.argv[5]), int(sys.argv[6]), Path(sys.argv[7]))
sys.path.insert(0, str(Path(wt) / 'green-area-backend'))
from gis_worker import ldd_provider as ldd  # noqa: E402

DEFAULT_LIMITS = {k: getattr(ldd, k) for k in ('MAX_ZIP_BYTES', 'MAX_EXPANDED_BYTES', 'MAX_MEMBER_BYTES',
                                                'MAX_FEATURES', 'MAX_COORDINATES')}
RAISED = {'MAX_ZIP_BYTES': 2 * 1024 ** 3, 'MAX_EXPANDED_BYTES': 2 * 1024 ** 3, 'MAX_MEMBER_BYTES': 2 * 1024 ** 3,
          'MAX_FEATURES': 10 ** 7, 'MAX_COORDINATES': 10 ** 9}


def crs_of(zb):
    with zipfile.ZipFile(io.BytesIO(zb)) as z:
        prj = [i for i in z.namelist() if i.lower().endswith('.prj') and PurePosixPath(i).name.lower().startswith('lu_')]
        t = z.read(prj[0]).decode('ascii', 'replace').replace(' ', '').upper()
    return 'EPSG:32647' if '47N' in t else ('EPSG:32648' if '48N' in t else None)


def assess(zb, limits):
    for k, v in limits.items():
        setattr(ldd, k, v)
    sha = hashlib.sha256(zb).hexdigest()
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / (sha + '.zip')).write_bytes(zb)
        req = {'upload_id': '33333333-3333-4333-8333-333333333333',
               'manifest': {'schema_version': 1, 'provider': 'real', 'sha256': sha, 'byte_size': len(zb),
                            'provenance': 'local-ldd-upload-v1', 'crs': crs_of(zb), 'data_kind': 'polygon',
                            'attributes': list(ldd.REQUIRED_FIELDS)},
               'input_hash': 'a' * 64, 'input_revision': 1, 'attempt_number': 1, 'province': province,
               'data_year': year, 'encoding': 'auto'}
        try:
            ldd.check_request(req)
        except Exception as exc:  # noqa: BLE001
            return {'error_code': getattr(exc, 'code', type(exc).__name__), 'total': None, 'outside': None}
        report, details = ldd.assess(req, storage_root=Path(d))
    stats = report.get('statistics') or {}
    boundary = (details or {}).get('boundary') or {}
    return {'error_code': report.get('error_code'), 'total': stats.get('total_area_m2'),
            'outside': boundary.get('outside_area_m2'), 'features': stats.get('feature_count'),
            'source': (details or {}).get('boundary_source') or (details or {}).get('policy', {}).get('boundary_source')}


summary = json.loads((outdir / 'summary.json').read_text(encoding='utf-8'))
files = []
for d in summary['districts']:
    if not d.get('zipName'):
        continue
    if d.get('limits'):
        tambons = [t for t in summary.get('tambons') or [] if t.get('district') == d['name']]
        if not tambons:
            files.append((d['name'], d['zipName']))  # still over the limits; the validator will say so
        files += [(f"{d['name']}/{t['adm3_pcode']}", t['zipName']) for t in tambons if t.get('zipName')]
    else:
        files.append((d['name'], d['zipName']))

rows, tot, out, failed = [], 0.0, 0.0, []
for label, name in files:
    r = assess((outdir / name).read_bytes(), DEFAULT_LIMITS)
    if r['total'] is None or r['outside'] is None:
        failed.append((label, r['error_code']))
    else:
        tot += r['total']
        out += r['outside']
    rows.append([province, commit, 'per-file', label, name, r.get('features'), r['total'], r['outside'], r['error_code'] or ''])

whole = assess(src_zip.read_bytes(), RAISED)
for k, v in DEFAULT_LIMITS.items():
    setattr(ldd, k, v)
ratio_files = out / tot if tot else None
ratio_whole = whole['outside'] / whole['total'] if whole['total'] else None
rows.append([province, commit, 'per-file-sum', f'{len(files)} files ({len(failed)} without area)', '', '', tot, out,
             f'ratio={ratio_files!r}'])
rows.append([province, commit, 'whole-raised', 'whole province', src_zip.name, whole.get('features'), whole['total'],
             whole['outside'], f"ratio={ratio_whole!r} error_code={whole['error_code'] or ''}"])
new = not out_csv.exists()
with open(out_csv, 'a', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh, lineterminator='\n')
    if new:
        w.writerow(['province', 'commit', 'method', 'file_or_group', 'zip', 'features', 'total_area_m2',
                    'outside_area_m2', 'note'])
    w.writerows(rows)
print(json.dumps({'province': province, 'commit': commit, 'files': len(files), 'files_without_area': failed,
                  'per_file_total_m2': tot, 'per_file_outside_m2': out, 'per_file_ratio': ratio_files,
                  'whole_total_m2': whole['total'], 'whole_outside_m2': whole['outside'], 'whole_ratio': ratio_whole,
                  'whole_error_code': whole['error_code'],
                  'diff_ratio': None if ratio_files is None or ratio_whole is None else ratio_files - ratio_whole},
                 ensure_ascii=False))
