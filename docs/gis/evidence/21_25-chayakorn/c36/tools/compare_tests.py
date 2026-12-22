"""List the tests removed and added between C35 (tag) and C36, by name. Usage: python -I compare_tests.py <work folder> <vitest list C36>"""
import json, os, re, sys
from collections import Counter
W, LIST = sys.argv[1:3]; sys.stdout.reconfigure(encoding='utf-8')
read = lambda *p: open(os.path.join(W, *p), encoding='utf-8').read()
def py(text): return Counter((m[1], m[2]) for m in re.finditer(r'^(tests/\S+::.*?) (PASSED|FAILED|SKIPPED|ERROR|XFAIL|XPASS)\b', text, re.M))
def js(rows): return Counter((re.split(r'[\\/]src[\\/]', r['file'].replace('\\', '/'))[-1] + ' > ' + r['name'], '') for r in rows)
for kind, a, b in (('pytest (LF)', py(read('c35', 'logs', 'c35-merge-pytest-lf.log')), py(read('c36', 'logs', 'c36-pytest-lf.log'))),
                   ('vitest', js(json.loads(read('c35', 'logs', 'merge-vitest-list.json'))), js(json.load(open(LIST, encoding='utf-8'))))):
    na, nb = Counter(n for n, _ in a.elements()), Counter(n for n, _ in b.elements())
    print(f'== {kind}: C35 {sum(na.values())}, C36 {sum(nb.values())}, removed {sum((na - nb).values())}, added {sum((nb - na).values())}')
    for n in sorted((na - nb).elements()): print('  -', n)
    for n in sorted((nb - na).elements()): print('  +', n)
    same = [n for n in na if n in nb and {r for x, r in a if x == n} != {r for x, r in b if x == n}] if kind.startswith('pytest') else []
    print('  result changed for a kept test:', same or 'none')
