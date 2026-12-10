"""C30 step 1: pick 15 of the 50 Bangkok districts with seed 6.
Input: green-area-backend/data/thailand_districts.json at origin/main (2f96884). Order: sorted by the English name.
Usage: python -I -B c30_pick_districts.py <thailand_districts.json> <out.csv>"""
import csv
import json
import random
import sys

feats = json.load(open(sys.argv[1], encoding='utf-8'))['features']
bkk = sorted((f['properties'] for f in feats if f['properties']['province'] == 'Bangkok Metropolis'), key=lambda p: p['name'])
non = sorted((f['properties'] for f in feats if f['properties']['province'] == 'Nonthaburi'), key=lambda p: p['name'])
assert len(bkk) == 50 and len(non) == 6, (len(bkk), len(non))
rng = random.Random(6)
pick = rng.sample(range(len(bkk)), 15)
with open(sys.argv[2], 'w', encoding='utf-8-sig', newline='') as fh:
    w = csv.writer(fh)
    w.writerow(['province', 'level', 'order_in_sorted_list', 'name_en', 'name_th'])
    w.writerow(['Nonthaburi', 'province', '', 'Nonthaburi', ''])
    for i, p in enumerate(non):
        w.writerow(['Nonthaburi', 'amphoe', i, p['name'], p['name_th']])
    w.writerow(['Bangkok Metropolis', 'province', '', 'Bangkok Metropolis', ''])
    for i in pick:
        w.writerow(['Bangkok Metropolis', 'khet', i, bkk[i]['name'], bkk[i]['name_th']])
print('picked indexes (sample order):', pick)
