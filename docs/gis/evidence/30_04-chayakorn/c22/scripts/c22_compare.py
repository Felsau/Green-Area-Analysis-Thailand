"""C22 step 8: compare the system validator's result (c22_verify_assess.py JSON lines) with the C12 replay
(c12-verify.csv, round ocha_25) province by province.
Usage: python -I -B c22_compare.py <c12-verify.csv> <out.csv> <jsonl>...
"""
import csv
import json
import sys

c12 = {r['province']: r for r in csv.DictReader(open(sys.argv[1], encoding='utf-8-sig')) if r['round'] == 'ocha_25'}
recs, diags = {}, []
for p in sys.argv[3:]:
    diag = p.startswith('diag=')        # diag=<file>: extra rows labelled diagnostic, never replacing the main result
    for line in open(p[5:] if diag else p, encoding='utf-8'):
        if line.startswith('{'):
            r = json.loads(line)
            if diag:
                diags.append(r)
            else:
                recs[r['province']] = r
rows, mismatched = [], []
order = [(n, recs.get(n), '') for n in sorted(c12)] + [
    (r['province'], r, 'diagnostic: encoding ระบุเอง (%s)' % r.get('encoding_requested')) for r in diags]
for name, r, label in order:
    a = c12[name]
    row = {'province': name, 'package': a['package'], 'source_crs': a['source_crs'], 'run': label or 'main (encoding auto)'}
    if r is None or 'exception' in r:
        row.update(status='NOT_RUN', note=(r or {}).get('exception', 'missing'))
        if not label:
            mismatched.append(name)
        rows.append(row)
        continue
    b = r['boundary']
    c12_flag = a['flag_BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED'] == 'True'
    pairs = {
        'outside_province': (int(a['outside_province']), r['outside_province']),
        'flag': (c12_flag, r['flag_BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED']),
        'review_required': (int(a['review_required']), b['review']),
        'outside_minor': (int(a['outside_minor']), b['minor']),
        'outside_area_m2': (round(float(a['outside_area_m2']), 3), round(b['outside_area_m2'], 3)),
    }
    for k, (x, y) in pairs.items():
        row[f'{k}_c12'] = x
        row[f'{k}_c22'] = y
    same_main = pairs['outside_province'][0] == pairs['outside_province'][1] and pairs['flag'][0] == pairs['flag'][1]
    same_all = all(x == y for x, y in pairs.values())
    row['boundary_source_c22'] = r['boundary_source']
    row['boundary_sha256_c22'] = r['boundary_sha256']
    row['error_code_c22'] = r['error_code']
    row['parcels_c12'] = a['parcels']
    row['seconds_c22'] = r['seconds']
    row['status'] = 'MATCH' if same_all else ('MATCH_OUTSIDE_PROVINCE_AND_FLAG' if same_main else 'MISMATCH')
    row['note'] = ('the validator stopped at %s before the boundary check' % r['error_code']
                   if r['error_code'] not in ('OUTSIDE_PROVINCE', 'BOUNDARY_OUTSIDE_REVIEW_REQUIRED', 'BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED', None)
                   and not r['boundary']['fatal'] and not r['boundary']['minor'] else '')
    if not same_main and not label:
        mismatched.append(name)
    rows.append(row)
cols = ['province', 'run', 'package', 'source_crs', 'parcels_c12', 'outside_province_c12', 'outside_province_c22', 'flag_c12', 'flag_c22',
        'review_required_c12', 'review_required_c22', 'outside_minor_c12', 'outside_minor_c22', 'outside_area_m2_c12',
        'outside_area_m2_c22', 'boundary_source_c22', 'boundary_sha256_c22', 'error_code_c22', 'seconds_c22', 'status', 'note']
with open(sys.argv[2], 'w', encoding='utf-8-sig', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=cols, extrasaction='ignore')
    w.writeheader()
    w.writerows(rows)
from collections import Counter  # noqa: E402
main = [r for r in rows if r['run'].startswith('main')]
print('main rows', len(main), dict(Counter(r['status'] for r in main)), '| diagnostic rows', len(rows) - len(main))
print('outside_province total (main) c12', sum(r.get('outside_province_c12', 0) for r in main), 'c22', sum(r.get('outside_province_c22', 0) for r in main))
print('not flagged (main) c12', sum(1 for r in main if r.get('flag_c12') is False), 'c22', sum(1 for r in main if r.get('flag_c22') is False))
print('mismatched (outside_province or flag):', mismatched)
for r in rows:
    if r['status'] != 'MATCH':
        print(' ', r['province'], r['status'], {k: (r.get(k + '_c12'), r.get(k + '_c22')) for k in
              ('outside_province', 'flag', 'review_required', 'outside_minor', 'outside_area_m2')}, r.get('note', ''))
