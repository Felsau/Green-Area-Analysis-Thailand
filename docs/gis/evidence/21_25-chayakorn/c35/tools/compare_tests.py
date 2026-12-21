"""Compare test names and results across the three runs.

Usage: python -I compare_tests.py <logs folder>
pytest names come from the -v logs. vitest names come from <tree>-vitest-list.json
(`npx vitest list --json`); vitest results come from the summary in its log.
"""
import json
import os
import re
import sys
from collections import Counter

LOGS = sys.argv[1]
sys.stdout.reconfigure(encoding='utf-8')
TREES = ('main', 'c25', 'merge')


def read(name):
    return open(os.path.join(LOGS, name), encoding='utf-8').read()


def report(kind, names):
    main, c25, merge = (names[t] for t in TREES)
    added = main - c25
    print(f'\n== {kind}: names main {sum(main.values())}, c25 {sum(c25.values())}, merge {sum(merge.values())}')
    print(f'on main but not on c25 (added by main after the split): {sum(added.values())}')
    need = sum(c25.values()) + sum(added.values())
    print(f'needed on merge = c25 + added = {need}; merge has {sum(merge.values())} ({sum(merge.values()) - need:+d})')
    for label, side in (('main', main), ('c25', c25)):
        lost = side - merge
        print(f'on {label} but missing on merge: {sum(lost.values())}')
        for n in sorted(lost):
            print('   -', n)
    new = merge - (main | c25)
    print(f'only on merge: {sum(new.values())}')
    for n in sorted(new):
        print('   +', n)


ROW = re.compile(r'^(tests/\S.*?) (PASSED|FAILED|SKIPPED|ERROR|XFAIL|XPASS)\b', re.M)
py, passed = {}, {}
for t in TREES:
    text = read(f'c35-{t}-pytest.log')
    rows = ROW.findall(text)
    py[t] = Counter(n for n, _ in rows)
    passed[t] = Counter(n for n, r in rows if r == 'PASSED')
    print(f'{t:6} pytest rows', dict(Counter(r for _, r in rows)), '|', text.strip().splitlines()[-1])
    for n, r in rows:
        if r in ('FAILED', 'ERROR'):
            print('   ', r, n)
report('pytest, passed only', passed)
report('pytest, all collected', py)

vt = {}
for t in TREES:
    log = read(f'c35-{t}-vitest.log')
    print(f'\n{t:6} vitest', [x.strip() for x in log.splitlines() if re.match(r'\s+(Test Files|Tests)\s', x)])
    for x in log.splitlines():
        if re.match(r'\s*(FAIL|×)\s', x):
            print('   ', x.strip())
    items = json.loads(read(f'{t}-vitest-list.json'))
    vt[t] = Counter(re.sub(r'^.*?/green-area-frontend/', '', i['file'].replace('\\', '/')) + ' > ' + i['name'] for i in items)
report('vitest', vt)
