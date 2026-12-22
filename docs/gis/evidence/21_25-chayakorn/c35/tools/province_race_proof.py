"""Prove the race behind the CI failure of 79d48ab at all four places that open the NDVI/LST job form.

Usage: python -I province_race_proof.py <repo> <old commit> <new commit> <green-area-frontend of a scratch worktree>
Copies both test files at both commits as Zz*.test.js with one change: /provinces answers after 100 ms. Runs the
six tests that open the form, prints the result and deletes the copies. Expected: old all fail, new all pass.
"""
import re
import subprocess
import sys
from pathlib import Path

REPO, OLD, NEW, FRONT = sys.argv[1], sys.argv[2], sys.argv[3], Path(sys.argv[4])
sys.stdout.reconfigure(encoding='utf-8')
SRC = 'green-area-frontend/src/components/'
FAST = "if (path === '/provinces') return Promise.resolve("
SLOW = "if (path === '/provinces') return new Promise(done => setTimeout(done, 100)).then(() => "
TESTS = '|'.join(('processing form offers', 'leaves only the GEE source', 'offline processing requires backend readiness',
                  'GEE source appears only when', 'without backend GEE readiness'))
made = []
for label, commit in (('Old', OLD), ('New', NEW)):
    for name in ('GisDevTools', 'GisManagement'):
        text = subprocess.run(['git', '-C', REPO, 'show', f'{commit}:{SRC}{name}.test.js'], check=True, capture_output=True).stdout.decode('utf-8')
        assert text.count(FAST) == 1
        path = FRONT / 'src' / 'components' / f'Zz{label}{name}.test.js'
        path.write_bytes(text.replace(FAST, SLOW).encode('utf-8'))
        made.append(path)
try:
    p = subprocess.run(f'npx vitest run src/components/Zz -t "{TESTS}"', cwd=FRONT, shell=True, capture_output=True)
finally:
    for path in made:
        path.unlink()
out = re.sub(r'\x1b\[[0-9;]*m', '', p.stdout.decode('utf-8', 'replace'))
print(f'# /provinces answers after 100 ms; old = {OLD}, new = {NEW}; vitest exit {p.returncode}')
for line in out.splitlines():
    if re.match(r'\s*(✓|×|→|❯ src|Test Files|Tests)\s?', line):
        print(line.rstrip())
