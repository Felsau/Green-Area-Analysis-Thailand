"""C21: validate the per-district ZIPs written by c21-split-poc against the system validator at 7501cc8, and check
that splitting lost, duplicated or changed nothing.

  * Validator: gis_worker.ldd_provider.assess imported from a detached worktree of 7501cc8 (nothing there is edited).
    Limits are NOT raised: a district that is still too large fails with the validator's own code.
  * Rows: every source record (shapefile record content after its 8-byte header, and the .dbf record bytes) must
    appear in exactly one district ZIP, in the original order, byte for byte (so coordinates and Thai text are
    unchanged). The assignment comes from summary.json of the run; it is checked, not trusted.
  * .prj and .cpg must be byte-identical to the source; the .dbf header must be identical except the record count.
  * Field mapping: the mapping assess() reports for each district is compared with the one for the whole province
    (only when the whole-province ZIP itself is within the limits; otherwise that column says so).
Writes c21-validate.csv (one row per district) and prints a summary.
Usage: python -I -B c21_validate.py <worktree-7501cc8> <province EN> <province.zip> <split outdir> <data_year_ce> <out.csv> [summary.json]
The optional summary.json is for ZIPs saved from the browser (the page downloads ZIPs only): use the summary of a Node
harness run on the same inputs, after checking that its ZIPs are byte-identical to the browser ones.
"""
import csv
import hashlib
import io
import json
import shutil
import struct
import sys
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

wt, province, src_zip, outdir, year, out_csv = sys.argv[1], sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]), int(sys.argv[5]), Path(sys.argv[6])
sys.path.insert(0, str(Path(wt) / 'green-area-backend'))
from gis_worker import ldd_provider as ldd  # noqa: E402


def lu_parts(zbytes):
    """{ext: bytes} of the single LU_ layer in a ZIP (match by ASCII basename, as the splitter does)."""
    z = zipfile.ZipFile(io.BytesIO(zbytes))
    names = [i for i in z.infolist() if not i.is_dir()]
    shp = [i for i in names if PurePosixPath(i.filename).name.lower().startswith('lu_') and i.filename.lower().endswith('.shp')]
    if len(shp) != 1:
        raise SystemExit('STOP: %d LU_ layers' % len(shp))
    stem = shp[0].filename[:-4]
    return {i.filename[len(stem):].lower(): z.read(i) for i in names if i.filename.lower().startswith(stem.lower() + '.')
            and i.filename[len(stem):].lower() in ('.shp', '.shx', '.dbf', '.prj', '.cpg')}


def shp_records(b):
    out, pos = [], 100
    while pos + 8 <= len(b):
        n = struct.unpack('>i', b[pos + 4:pos + 8])[0] * 2
        out.append(b[pos + 8:pos + 8 + n])
        pos += 8 + n
    return out


def dbf_split(b):
    count, hlen, rlen = struct.unpack('<IHH', b[4:12])
    return b[:hlen], [b[hlen + i * rlen:hlen + (i + 1) * rlen] for i in range(count)], count


def crs_of(prj):
    t = prj.decode('ascii', 'replace')
    return 'EPSG:32647' if '47N' in t.replace(' ', '').upper() or '47N' in t else ('EPSG:32648' if '48N' in t.replace(' ', '').upper() else None)


def run_assess(zbytes, crs):
    sha = hashlib.sha256(zbytes).hexdigest()
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / (sha + '.zip')).write_bytes(zbytes)
        req = {'upload_id': '33333333-3333-4333-8333-333333333333',
               'manifest': {'schema_version': 1, 'provider': 'real', 'sha256': sha, 'byte_size': len(zbytes),
                            'provenance': 'local-ldd-upload-v1', 'crs': crs, 'data_kind': 'polygon',
                            'attributes': list(ldd.REQUIRED_FIELDS)},
               'input_hash': 'a' * 64, 'input_revision': 1, 'attempt_number': 1, 'province': province,
               'data_year': year, 'encoding': 'auto'}
        try:
            ldd.check_request(req)
        except Exception as exc:  # noqa: BLE001 - e.g. byte_size over the upload limit
            return {'valid': False, 'error_code': getattr(exc, 'code', type(exc).__name__), 'field_mapping': None, 'errors': {}}
        report, details = ldd.assess(req, storage_root=Path(d))
        return {'valid': report.get('valid'), 'error_code': report.get('error_code'),
                'field_mapping': (details or {}).get('field_mapping'),
                'errors': {e['code']: e['count'] for e in report.get('errors', [])}}


src_bytes = src_zip.read_bytes()
src = lu_parts(src_bytes)
s_shp = shp_records(src['.shp'])
s_head, s_dbf, s_count = dbf_split(src['.dbf'])
crs = crs_of(src['.prj'])
summary_path = Path(sys.argv[7]) if len(sys.argv) > 7 else outdir / 'summary.json'
summary = json.loads(summary_path.read_text(encoding='utf-8'))
assign = summary['assignment']
names = summary['districtNames']
whole = run_assess(src_bytes, crs) if len(src_bytes) <= ldd.MAX_ZIP_BYTES else None

rows, seen = [], [0] * s_count
for d in summary['districts']:
    zname = d.get('zipName')
    di = names.index(d['name'])
    expected = [i for i, a in enumerate(assign) if a == di]
    row = {'district': d['name'], 'name_th': d.get('name_th', ''), 'zip': zname, 'records_summary': d['records']}
    if not zname or not (outdir / zname).exists():
        row.update(status='NO_ZIP', note='no records or file missing')
        rows.append(row)
        continue
    zb = (outdir / zname).read_bytes()
    p = lu_parts(zb)
    o_shp = shp_records(p['.shp'])
    o_head, o_dbf, o_count = dbf_split(p['.dbf'])
    same_rows = (o_count == len(expected) and len(o_shp) == len(expected)
                 and all(o_dbf[k] == s_dbf[i] and o_shp[k] == s_shp[i] for k, i in enumerate(expected)))
    for i in expected:
        seen[i] += 1
    header_ok = o_head[:4] == s_head[:4] and o_head[8:] == s_head[8:]
    prj_ok = p['.prj'] == src['.prj']
    cpg_ok = p.get('.cpg') == src.get('.cpg')
    a = run_assess(zb, crs)
    mapping_same = None if whole is None or whole['field_mapping'] is None else (a['field_mapping'] == whole['field_mapping'])
    row.update(records_zip=o_count, zip_bytes=len(zb), rows_identical_in_order=same_rows, dbf_header_identical_except_count=header_ok,
               prj_identical=prj_ok, cpg_identical=cpg_ok, valid=a['valid'], error_code=a['error_code'] or '',
               errors=json.dumps(a['errors'], ensure_ascii=False), field_mapping=json.dumps(a['field_mapping'], ensure_ascii=False),
               field_mapping_same_as_whole=('whole province over limits' if whole is None else mapping_same),
               status='PASS' if (a['valid'] and same_rows and header_ok and prj_ok and cpg_ok) else 'FAIL', note='')
    rows.append(row)

null_count = sum(1 for a in assign if a < 0)
dupes = sum(1 for i, c in enumerate(seen) if c > 1)
lost = sum(1 for i, c in enumerate(seen) if c == 0 and assign[i] >= 0)
cols = ['district', 'name_th', 'zip', 'records_summary', 'records_zip', 'zip_bytes', 'status', 'valid', 'error_code', 'errors',
        'rows_identical_in_order', 'dbf_header_identical_except_count', 'prj_identical', 'cpg_identical', 'field_mapping',
        'field_mapping_same_as_whole', 'note']
with open(out_csv, 'w', encoding='utf-8-sig', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=cols, extrasaction='ignore')
    w.writeheader()
    w.writerows(rows)
print(json.dumps({'province': province, 'source_records': s_count, 'records_in_zips': sum(r.get('records_zip', 0) for r in rows),
                  'null_records': null_count, 'duplicated': dupes, 'lost': lost, 'moved': summary.get('movedRecords'),
                  'districts': len(rows), 'pass': sum(r['status'] == 'PASS' for r in rows),
                  'fail': [(r['district'], r.get('error_code')) for r in rows if r['status'] != 'PASS'],
                  'whole_province_assess': whole and {k: whole[k] for k in ('valid', 'error_code')},
                  'whole_field_mapping': whole and whole['field_mapping']}, ensure_ascii=False))
