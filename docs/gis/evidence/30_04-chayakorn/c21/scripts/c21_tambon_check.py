"""C21 round 2 checks (stdlib only).

1) same-as-before: for every district ZIP present in both <old_dir> and <new_dir>, compare the SHA-256 of each
   member (.shp .shx .dbf .prj .cpg) inside the ZIPs (not the ZIP files themselves).
2) tambon split: for a district ZIP <district.zip> and its tambon ZIPs <district>_<pcode>.zip, check that the
   tambon records together are exactly the district records: same count, no duplicates, none missing, each
   .dbf row and each .shp record content byte-identical, and original order kept inside every tambon.

Usage: python -I c21_tambon_check.py <old_dir> <new_dir> <csv_out> [<district_base> ...]
"""
import csv
import glob
import hashlib
import os
import struct
import sys
import zipfile

EXTS = ('.shp', '.shx', '.dbf', '.prj', '.cpg')


def members(path):
    with zipfile.ZipFile(path) as z:
        return {os.path.splitext(n)[1].lower(): z.read(n) for n in z.namelist()}


def dbf_rows(b):
    nrec, hlen, rlen = struct.unpack('<IHH', b[4:12])
    return [b[hlen + i * rlen: hlen + (i + 1) * rlen] for i in range(nrec)]


def shp_records(shp, shx):
    out = []
    for i in range((len(shx) - 100) // 8):
        off, clen = struct.unpack('>ii', shx[100 + i * 8: 108 + i * 8])
        out.append(shp[off * 2 + 8: off * 2 + 8 + clen * 2])  # content only (record numbers are renumbered)
    return out


old_dir, new_dir, out_csv = sys.argv[1:4]
bases = sys.argv[4:]
rows = []
for new_zip in sorted(glob.glob(os.path.join(new_dir, '*.zip'))):
    name = os.path.basename(new_zip)
    old_zip = os.path.join(old_dir, name)
    if not os.path.exists(old_zip):
        continue
    a, b = members(old_zip), members(new_zip)
    for ext in EXTS:
        ha = hashlib.sha256(a[ext]).hexdigest() if ext in a else ''
        hb = hashlib.sha256(b[ext]).hexdigest() if ext in b else ''
        rows.append(['same_as_round1', name, ext, ha, hb, ha == hb])
same = [r for r in rows if r[0] == 'same_as_round1']
print(f'same_as_round1: zips={len({r[1] for r in same})} members={len(same)} equal={sum(r[5] for r in same)}')

for base in bases:
    d = members(os.path.join(new_dir, base + '.zip'))
    drows, drecs = dbf_rows(d['.dbf']), shp_records(d['.shp'], d['.shx'])
    assert len(drows) == len(drecs)
    key = {}
    for i, (r, s) in enumerate(zip(drows, drecs)):
        key.setdefault((r, s), []).append(i)
    seen, total, ordered, bad_bytes = [], 0, True, 0
    tambon_zips = sorted(glob.glob(os.path.join(new_dir, base + '_TH*.zip')))
    for tz in tambon_zips:
        t = members(tz)
        trows, trecs = dbf_rows(t['.dbf']), shp_records(t['.shp'], t['.shx'])
        idx = []
        for r, s in zip(trows, trecs):
            cand = key.get((r, s))
            if not cand:
                bad_bytes += 1
                continue
            idx.append(cand.pop(0))
        ordered &= idx == sorted(idx)
        seen += idx
        total += len(trows)
        same_header = t['.prj'] == d['.prj'] and t.get('.cpg') == d.get('.cpg')
        rows.append(['tambon', os.path.basename(tz), 'records', len(trows), '', same_header])
    dup = len(seen) - len(set(seen))
    missing = len(drows) - len(set(seen))
    print(f'{base}: district_records={len(drows)} tambon_zips={len(tambon_zips)} tambon_records={total} '
          f'duplicates={dup} missing={missing} not_byte_identical={bad_bytes} order_kept={ordered}')
    rows.append(['tambon_total', base, 'district_records', len(drows), total,
                 dup == 0 and missing == 0 and bad_bytes == 0 and ordered])

with open(out_csv, 'w', newline='', encoding='utf-8') as fh:
    w = csv.writer(fh, lineterminator='\n')
    w.writerow(['check', 'file', 'member_or_item', 'round1_or_value', 'round2_or_value', 'ok'])
    w.writerows(rows)
