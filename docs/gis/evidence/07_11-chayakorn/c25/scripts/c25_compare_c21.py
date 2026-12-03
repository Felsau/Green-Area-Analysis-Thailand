"""C25 result 2: the set share from ldd_policy.set_outside equals the whole-province check (C21) within rounding.

Reads ../../30_04-chayakorn/c21/round2/c21-province-ratio.csv (per-file total/outside from the system validator
at each commit, and the whole-province diagnostic). Per-file outside areas are rounded to 3 decimals first, as
audit_summary stores them (ldd_provider.py), because that is what migration 055 sums in the database.
Usage: python -I -B c25_compare_c21.py <green-area-backend dir> <c21-province-ratio.csv> <out.csv>
"""
import csv
import sys

sys.path.insert(0, sys.argv[1])
from gis_worker import ldd_policy  # noqa: E402

rows = list(csv.DictReader(open(sys.argv[2], encoding='utf-8')))
out = []
for province in sorted({r['province'] for r in rows}):
    for commit in sorted({r['commit'] for r in rows}):
        sel = [r for r in rows if r['province'] == province and r['commit'] == commit]
        files = [r for r in sel if r['method'] == 'per-file']
        whole = [r for r in sel if r['method'] == 'whole-raised'][0]
        groups = [('all files', files)]
        if province == 'Nakhon Ratchasima':
            groups.append(('PakChong 12 tambons', [r for r in files if r['file_or_group'].startswith('PakChong/')]))
        for label, part_rows in groups:
            parts = [{'total_area_m2': float(r['total_area_m2']), 'outside_area_m2': round(float(r['outside_area_m2']), 3)} for r in part_rows]
            share, flagged, reasons = ldd_policy.set_outside(parts)
            per_file_flags = sum(1 for p in parts if p['outside_area_m2'] > p['total_area_m2'] * ldd_policy.DATASET_OUTSIDE_SHARE_MAX
                                 and p['outside_area_m2'] > ldd_policy.DATASET_OUTSIDE_MIN_M2)
            ref = float(whole['outside_area_m2']) / float(whole['total_area_m2']) if label == 'all files' else None
            out.append([province, commit, label, len(parts), f'{share:.12f}', '' if ref is None else f'{ref:.12f}',
                        '' if ref is None else f'{share - ref:.3e}', flagged, ';'.join(reasons), per_file_flags])
with open(sys.argv[3], 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh, lineterminator='\n')
    w.writerow(['province', 'commit', 'group', 'files', 'set_share', 'whole_province_share', 'difference', 'set_flagged',
                'set_reasons', 'files_flagged_by_old_per_file_rule'])
    w.writerows(out)
for r in out:
    print(r)
