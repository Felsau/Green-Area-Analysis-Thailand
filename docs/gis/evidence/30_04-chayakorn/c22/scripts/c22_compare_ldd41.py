"""C22 step 1: compare the 41 ldd-package features of the C12 file with the C17 asset, feature by feature.

Each feature is serialized the same way the assets are written:
json.dumps(feature, ensure_ascii=True, separators=(',', ':'), sort_keys=True), then compared byte for byte and by SHA256.
Usage: python -I c22_compare_ldd41.py <c17_asset.json> <c12_asset.json>
"""
import hashlib
import json
import sys


def ser(obj):
    return json.dumps(obj, ensure_ascii=True, separators=(',', ':'), sort_keys=True).encode('ascii')


def load(path):
    raw = open(path, 'rb').read()
    return raw, json.loads(raw)


c17_raw, c17 = load(sys.argv[1])
c12_raw, c12 = load(sys.argv[2])
print('c17', len(c17_raw), hashlib.sha256(c17_raw).hexdigest())
print('c12', len(c12_raw), hashlib.sha256(c12_raw).hexdigest())
print('c17 re-serialized equals file bytes:', ser(c17) == c17_raw)
print('c12 re-serialized equals file bytes:', ser(c12) == c12_raw)
a = [f for f in c17['features'] if f['properties']['source'] == 'ldd-package']
b = [f for f in c12['features'] if f['properties']['source'] == 'ldd-package']
print('ldd-package features: c17', len(a), 'c12', len(b))
print('feature order (all 77 names) identical:',
      [f['properties']['name'] for f in c17['features']] == [f['properties']['name'] for f in c12['features']])
bmap = {f['properties']['name']: f for f in b}
same = 0
for f in a:
    n = f['properties']['name']
    x, y = ser(f), ser(bmap[n]) if n in bmap else b''
    ok = x == y
    same += ok
    print(f"{n}\t{'IDENTICAL' if ok else 'DIFFERENT'}\t{len(x)}\t{hashlib.sha256(x).hexdigest()[:16]}\t{hashlib.sha256(y).hexdigest()[:16]}")
print('identical', same, 'of', len(a))
others = sorted({f['properties']['source'] for f in c12['features']} - {'ldd-package'})
print('c12 other sources:', others, sum(1 for f in c12['features'] if f['properties']['source'] != 'ldd-package'))
md_c17, md_c12 = c17['metadata'], c12['metadata']
print('metadata keys c17:', sorted(md_c17))
print('metadata keys c12:', sorted(md_c12))
for k in sorted(set(md_c17) | set(md_c12)):
    if md_c17.get(k) != md_c12.get(k):
        print('metadata differs:', k, '|', json.dumps(md_c17.get(k)), '->', json.dumps(md_c12.get(k)))
print('top-level keys equal:', sorted(c17) == sorted(c12), sorted(c12))
