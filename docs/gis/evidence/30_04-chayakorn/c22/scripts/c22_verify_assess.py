"""C22 step 8: run the system validator as edited for C22 (gis_worker.ldd_provider.assess, reading the pinned
province_boundaries_ldd.json f08e0a55...) on the real LDD package of each of the 36 provinces whose outline is now
ocha-cod-ab, and record the boundary result.

Not the C12 replay: assess itself runs, end to end, on the package ZIP from ldd-77 (Lop Buri: the inner ZIP named in
c12-verify.csv, as C10/C12 read it). The only change is in memory, for this run: the validator's size limits
(MAX_ZIP_BYTES, MAX_EXPANDED_BYTES, MAX_MEMBER_BYTES, MAX_FEATURES, MAX_COORDINATES) are raised, because nearly every
real package is larger than the upload limits; the boundary rules are untouched. The package is copied to a scratch
storage folder as <sha256>.zip (what assess reads) and removed afterwards.

Usage: python -I -B c22_verify_assess.py <clone> <ldd-77> <c12-verify.csv> <c10-report.csv> <scratch> <out.jsonl> <province>...
"""
import csv
import hashlib
import io
import json
import shutil
import sys
import time
import zipfile
from pathlib import Path, PurePosixPath

clone, ldd77, c12_csv, c10_csv, scratch, out = (Path(a) for a in sys.argv[1:7])
provinces = sys.argv[7:]
sys.path.insert(0, str(clone / 'green-area-backend'))
from gis_worker import ldd_provider as ldd  # noqa: E402

RAISED = {'MAX_ZIP_BYTES': 2 * 1024 ** 3, 'MAX_EXPANDED_BYTES': 2 * 1024 ** 3, 'MAX_MEMBER_BYTES': 2 * 1024 ** 3,
          'MAX_FEATURES': 10 ** 7, 'MAX_COORDINATES': 10 ** 9}   # bytes limits are also read() sizes, so not unbounded
LIMITS = {k: getattr(ldd, k) for k in RAISED}
for k, v in RAISED.items():
    setattr(ldd, k, v)

# Main run: 'auto' (the upload default). A diagnostic run may name an encoding the upload form accepts
# (ldd_provider.ENCODINGS: auto, utf-8, cp874, tis-620) through the environment variable C22_ENCODING.
import os  # noqa: E402
ENCODING = os.environ.get('C22_ENCODING', 'auto')
assert ENCODING in ldd.ENCODINGS, ENCODING
c12 = {r['province']: r for r in csv.DictReader(open(c12_csv, encoding='utf-8-sig')) if r['round'] == 'ocha_25'}
year = {r['province_en']: int(r['year_be']) for r in csv.DictReader(open(c10_csv, encoding='utf-8-sig'))}


def member_name(info):
    if info.flag_bits & 0x800:
        return info.filename
    raw = info.filename.encode('cp437')
    for enc in ('utf-8', 'cp874'):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return info.filename


def package_bytes(chain):
    parts = [p.strip() for p in chain.split(' > ')]
    raw = (ldd77 / parts[0]).read_bytes()
    for inner in parts[1:]:
        z = zipfile.ZipFile(io.BytesIO(raw))
        hits = [i for i in z.infolist() if PurePosixPath(member_name(i)).name == inner]
        if len(hits) != 1:
            raise SystemExit(f'STOP: inner zip {inner!r} found {len(hits)} times')
        raw = z.read(hits[0])
    return raw


scratch.mkdir(parents=True, exist_ok=True)
with open(out, 'a', encoding='utf-8') as fh:
    for name in provinces:
        t0 = time.perf_counter()
        row = c12[name]
        raw = package_bytes(row['package'])
        sha = hashlib.sha256(raw).hexdigest()
        folder = scratch / sha[:12]
        folder.mkdir(exist_ok=True)
        (folder / (sha + '.zip')).write_bytes(raw)
        request = {'upload_id': '22222222-2222-4222-8222-222222222222',
                   'manifest': {'schema_version': 1, 'provider': 'real', 'sha256': sha, 'byte_size': len(raw),
                                'provenance': 'local-ldd-upload-v1', 'crs': row['source_crs'], 'data_kind': 'polygon',
                                'attributes': list(ldd.REQUIRED_FIELDS)},
                   'input_hash': 'a' * 64, 'input_revision': 1, 'attempt_number': 1, 'province': name,
                   'data_year': year[name] - 543, 'encoding': ENCODING}
        del raw
        try:
            report, details = ldd.assess(request, storage_root=folder)
            errors = {e['code']: e['count'] for e in report.get('errors', [])}
            warnings = {w['code']: w['count'] for w in report.get('warnings', [])}
            rec = {'province': name, 'package': row['package'], 'package_sha256': sha, 'source_crs': row['source_crs'],
                   'valid': report.get('valid'), 'error_code': report.get('error_code'),
                   'boundary_sha256': report.get('boundary_sha256'), 'boundary_source': details.get('boundary_source'),
                   'outcome': details.get('outcome'), 'boundary': details.get('boundary'),
                   'outside_province': errors.get('OUTSIDE_PROVINCE', 0),
                   'flag_BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED': 'BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED' in errors,
                   'errors': errors, 'warnings': warnings, 'checks': report.get('checks'),
                   'feature_outcomes': details.get('feature_outcomes')}
        except Exception as exc:  # noqa: BLE001 - recorded
            rec = {'province': name, 'package': row['package'], 'exception': f'{type(exc).__name__}: {exc}'}
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        rec['encoding_requested'] = ENCODING
        rec['limits_raised_in_memory'] = {k: [v, RAISED[k]] for k, v in LIMITS.items()}
        rec['seconds'] = round(time.perf_counter() - t0, 1)
        print(json.dumps(rec, ensure_ascii=False), file=fh, flush=True)
        print(name, rec.get('outside_province'), rec.get('flag_BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED'),
              rec.get('error_code'), rec.get('exception', ''), rec['seconds'], flush=True)
