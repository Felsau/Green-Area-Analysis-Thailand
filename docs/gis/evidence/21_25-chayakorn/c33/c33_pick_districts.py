"""C33 step 1: list the areas to export for three provinces, at most 8 districts each, picked with seed 6.
Input: green-area-backend/data/thailand_districts.json at origin/main (6fda73c). Order: sorted by the English name.
Each province starts from a new random.Random(6). A province with 8 districts or fewer uses all of them, without sampling.
Usage: python -I -B c33_pick_districts.py <thailand_districts.json> <out.csv>"""
import csv
import hashlib
import json
import random
import sys

SHA256 = '67f3bc8ecf235603df11705164d12639929cc327f036e2b67c5c426313aac1b5'
PROVINCES = [('Samut Prakan', 'สมุทรปราการ', 6), ('Phra Nakhon Si Ayutthaya', 'พระนครศรีอยุธยา', 15), ('Chon Buri', 'ชลบุรี', 11)]
SEED, LIMIT = 6, 8

sys.stdout.reconfigure(encoding='utf-8')
raw = open(sys.argv[1], 'rb').read()
assert hashlib.sha256(raw).hexdigest() == SHA256, 'not the file of 6fda73c'
feats = json.loads(raw)['features']
rows = []
for province, province_th, expected in PROVINCES:
    items = sorted((f['properties'] for f in feats if f['properties']['province'] == province), key=lambda p: p['name'])
    assert len(items) == expected and len({p['name'] for p in items}) == expected, (province, len(items))
    pick = list(range(len(items))) if len(items) <= LIMIT else random.Random(SEED).sample(range(len(items)), LIMIT)
    rows.append([province, 'province', '', province, province_th])
    rows += [[province, 'amphoe', i, items[i]['name'], items[i]['name_th']] for i in pick]
    print(f'{province}: {len(pick)} of {len(items)}, indexes (sample order): {pick}')
assert len(rows) == 25, len(rows)
with open(sys.argv[2], 'w', encoding='utf-8-sig', newline='') as fh:
    w = csv.writer(fh)
    w.writerow(['province', 'level', 'order_in_sorted_list', 'name_en', 'name_th'])
    w.writerows(rows)
print('areas:', len(rows))
