"""First differing byte of two assets, plus a per-feature comparison. Usage: python -I c22_firstdiff.py <expected> <actual>"""
import json
import sys

a = open(sys.argv[1], 'rb').read()
b = open(sys.argv[2], 'rb').read()
print('expected', len(a), 'actual', len(b))
i = next((k for k in range(min(len(a), len(b))) if a[k] != b[k]), None)
print('first differing byte offset:', i)
if i is not None:
    print('expected context:', a[max(0, i - 120):i + 80].decode('ascii'))
    print('actual   context:', b[max(0, i - 120):i + 80].decode('ascii'))
ja, jb = json.loads(a), json.loads(b)


def ser(o):
    return json.dumps(o, ensure_ascii=True, separators=(',', ':'), sort_keys=True)


print('metadata equal:', ja['metadata'] == jb['metadata'])
if ja['metadata'] != jb['metadata']:
    print(' expected', ser(ja['metadata']))
    print(' actual  ', ser(jb['metadata']))
diff = []
for fa, fb in zip(ja['features'], jb['features']):
    n = fa['properties']['name']
    if ser(fa) != ser(fb):
        pa, pb = fa['properties'], fb['properties']
        ca, cb = fa['geometry']['coordinates'], fb['geometry']['coordinates']
        flat = lambda c: [x for x in c] if isinstance(c[0], (int, float)) else [y for z in c for y in flat(z)]
        xa, xb = flat(ca), flat(cb)
        nd = sum(1 for p, q in zip(xa, xb) if p != q)
        maxd = max((abs(p - q) for p, q in zip(xa, xb)), default=0)
        diff.append(n)
        print(f'DIFF {n}: props_equal={pa == pb} props_expected={ser(pa)} props_actual={ser(pb)} '
              f'type {fa["geometry"]["type"]}/{fb["geometry"]["type"]} numbers {len(xa)}/{len(xb)} '
              f'differing_numbers={nd} max_abs_diff={maxd:.2e} bytes {len(ser(fa))}/{len(ser(fb))}')
print('features differing:', len(diff), 'of', len(ja['features']))
