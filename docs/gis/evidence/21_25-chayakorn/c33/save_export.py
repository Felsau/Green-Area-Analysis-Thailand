"""C33 step 2: save the CSV files that the web page built, as captured in this session's browser log.
The page's own CSV button makes the file; the browser tool prints it once as gzip+base64 with its SHA256.
This script reads those prints from the log, checks length and SHA256, and writes export/ and export-manifest.csv.
Usage: python -I -B save_export.py <session log .jsonl> <folder>"""
import base64
import csv
import gzip
import hashlib
import json
import pathlib
import re
import sys
from urllib.parse import parse_qs, urlsplit

sys.stdout.reconfigure(encoding='utf-8')
root = pathlib.Path(sys.argv[2])
areas = {(a['province'], '' if a['level'] == 'province' else a['name_en'])
         for a in csv.DictReader(open(root / 'c33-export-list.csv', encoding='utf-8-sig'))}
found = {}


def texts(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from texts(v)
    elif isinstance(node, list):
        for v in node:
            yield from texts(v)


for line in open(sys.argv[1], encoding='utf-8'):
    if 'C33EXPORT' not in line:
        continue
    entry = json.loads(line)
    if entry.get('type') != 'user':
        continue
    for text in texts(entry.get('message')):
        for body in re.findall(r'"C33EXPORT(\{.*?\})C33END"', text):
            item = json.loads(json.loads('"' + body + '"'))
            raw = gzip.decompress(base64.b64decode(item['gz'], validate=True))
            assert len(raw) == item['bytes'] and hashlib.sha256(raw).hexdigest() == item['sha256'], item['name']
            q = parse_qs(urlsplit(item['url']).query)
            area = (q['p'][0], q.get('d', [''])[0])
            assert area in areas, area
            found[area] = (item, raw)
(root / 'export').mkdir(exist_ok=True)
with open(root / 'export-manifest.csv', 'w', encoding='utf-8', newline='') as fh:
    w = csv.writer(fh, lineterminator='\n')
    w.writerow(['file', 'source_name', 'bytes', 'sha256', 'year', 'points_shown', 'url', 'captured_at', 'cache_note'])
    for (p, d), (item, raw) in sorted(found.items()):
        name = p + ('-' + d if d else '') + '.csv'
        (root / 'export' / name).write_bytes(raw)
        years = set(item['years'])
        w.writerow([name, item['name'], item['bytes'], item['sha256'], '/'.join(sorted(years)), item['shown'], item['url'], item['at'], item['cache']])
print(f'saved {len(found)} of {len(areas)}; still missing: {sorted(areas - set(found))}')
