"""C33 step 2: check that every area in c33-export-list.csv has one CSV exported from the web page.
Reads export/<province>[-<district>].csv and export-manifest.csv. Prints the number of points per area and any problem.
Usage: python -I -B c33_check_exports.py <folder>"""
import csv
import hashlib
import io
import pathlib
import sys

sys.stdout.reconfigure(encoding='utf-8')
root = pathlib.Path(sys.argv[1])
areas = list(csv.DictReader(open(root / 'c33-export-list.csv', encoding='utf-8-sig')))
manifest = {r['file']: r for r in csv.DictReader(open(root / 'export-manifest.csv', encoding='utf-8'))}
problems, total, expected = [], 0, set()
for a in areas:
    name = a['province'] + ('' if a['level'] == 'province' else '-' + a['name_en']) + '.csv'
    expected.add(name)
    path = root / 'export' / name
    if not path.exists():
        problems.append(f'{name}: missing')
        continue
    raw = path.read_bytes()
    rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))))
    if rows[0][:2] != ['Planting recommendation', a['province']]:
        problems.append(f'{name}: header {rows[0]}')
    if a['level'] == 'amphoe' and not (len(rows[0]) > 2 and rows[0][2].endswith(a['name_th'])):
        problems.append(f'{name}: district in the file is {rows[0][2:]}, expected {a["name_th"]}')
    if a['level'] == 'province' and any(rows[0][2:]):
        problems.append(f'{name}: a province file names a district {rows[0][2:]}')
    start = next(i for i, r in enumerate(rows) if r[:1] == ['Top Locations']) + 2
    points = []
    for r in rows[start:]:
        if not r or not r[0].isdigit():
            break
        points.append((int(r[0]), float(r[1]), float(r[2]), float(r[3])))
    if [p[0] for p in points] != list(range(1, len(points) + 1)):
        problems.append(f'{name}: ranks are not 1..{len(points)}')
    m = manifest.get(name)
    if not m or m['sha256'] != hashlib.sha256(raw).hexdigest():
        problems.append(f'{name}: not in the manifest with this sha256')
    elif m['year'] != '2025':
        problems.append(f'{name}: year {m["year"]}')
    total += len(points)
    print(f'{len(points):3d}  {name}')
extra = {p.name for p in (root / 'export').glob('*')} - expected
if extra:
    problems.append(f'unexpected files: {sorted(extra)}')
print(f'areas {len(areas)}, points before removing duplicates {total}')
print('\n'.join(problems) or 'no problems')
sys.exit(bool(problems))
