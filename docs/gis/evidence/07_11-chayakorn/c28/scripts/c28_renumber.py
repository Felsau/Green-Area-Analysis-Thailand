"""C28: renumber our migrations 053->055, 054->056, 055->057 in green-area-c17 (branch 07_11-chayakorn-c25).

Usage: python -I -B renumber.py <repo>
1. git mv files (055 first so names never collide).
2. One regex pass per file (no value is mapped twice):
   - zero-padded tokens 053/054/055 not inside a hex string -> 055/056/057
   - in our migrations and operator scripts only: ledger integers 52-55 -> 54-57 (version=, version>=, VALUES(,
     allow=(..)) and BASELINE_052 -> BASELINE_054
   - our 055 (old 053) guard: the predecessor sha 052 -> leader's 054 sha
3. Recompute sha256 of 055, 056, 057 in order and replace each old sha everywhere in our files.
Prints a JSON record of renames, per-file replacement counts and old/new sha.
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(sys.argv[1])
BASE = '7501cc8'
LEADER_054_SHA = 'c7d0c34b12446ede383b863172f7ac6b459cd45483e676a209ae8d9c739be52b'
SHA_052 = '329ce1a52a47db9735a8fca99488e00f0881c0403a4878268f07c77f6f229875'
OLD_SHA = {'053': '7db4320ec7b651a0c823d483469771e9af176829b5c5fbb87a713f707a0fe9a3',
           '054': '288a38b77419fd363149cbfdbadca42acc9ba9912ef428d772aa017e15723862',
           '055': '23d08f4aad9c6a1b0407146d6998b3f2f909581e5ba60e26301bc981908aaa33'}
TOK = {'053': '055', '054': '056', '055': '057'}
INT = {'52': '54', '53': '55', '54': '56', '55': '57'}
MIG = 'green-area-backend/migrations/'
RENAMES = []
for old in ('055', '054', '053'):
    new = TOK[old]
    for pat in (f'{MIG}{old}_gis_ldd_*.sql', f'dev/gis_local/t0-rebuild/upload-{old}-approval.json',
                f'dev/gis_local/upload_{old}_local.py', f'dev/gis_local/upload_{old}_lifecycle.sql'):
        for p in sorted(REPO.glob(pat)):
            src = p.relative_to(REPO).as_posix()
            dst = src.replace(f'/{old}_', f'/{new}_').replace(f'-{old}-', f'-{new}-').replace(f'_{old}_', f'_{new}_')
            subprocess.run(['git', '-C', str(REPO), 'mv', src, dst], check=True)
            RENAMES.append((src, dst))


def git(*a):
    return subprocess.run(['git', '-C', str(REPO), *a], check=True, capture_output=True, text=True).stdout


files = [f for f in git('diff', '--name-only', '-M', BASE, '--cached').split() + git('diff', '--name-only', BASE).split()]
files = sorted(set(f for f in files if (REPO / f).exists() and not f.endswith('province_boundaries_ldd.json')))

ANY = re.compile(r'(?P<tok>(?<![0-9A-Fa-f])05[345](?![0-9A-Fa-f]))')
LEDGER = re.compile(r'(?P<tok>(?<![0-9A-Fa-f])05[345](?![0-9A-Fa-f]))'
                    r'|(?<=version=)(?P<v1>5[2-5])\b|(?<=version>=)(?P<v2>5[2-5])\b|(?<=VALUES\()(?P<v3>5[2-5])\b'
                    r'|(?<=allow=\()(?P<v4>5[2-5])\b|(?<=else \()(?P<v5>5[2-5])\b|(?<=\(5[2-5], )(?P<v6>5[2-5])(?=\))'
                    r'|(?P<base>BASELINE_052)')


def sub(m):
    if m.group('tok'):
        return TOK[m.group('tok')]
    if m.groupdict().get('base'):
        return 'BASELINE_054'
    for k in ('v1', 'v2', 'v3', 'v4', 'v5', 'v6'):
        if m.groupdict().get(k):
            return INT[m.group(k)]
    raise AssertionError(m.group(0))


counts = {}
for f in files:
    p = REPO / f
    raw = p.read_bytes()
    text = raw.decode('utf-8')
    ledger = f.startswith(MIG + '05') or re.match(r'dev/gis_local/upload_05[5-7]_local\.py$', f)
    new, n = (LEDGER if ledger else ANY).subn(sub, text)
    if f == f'{MIG}055_gis_ldd_boundary_asset_v2.sql':
        assert new.count(SHA_052) == 1
        new = new.replace(SHA_052, LEADER_054_SHA)
        n += 1
    if n:
        p.write_bytes(new.encode('utf-8'))
        counts[f] = n

shas = {}
for old, new in (('053', '055'), ('054', '056'), ('055', '057')):
    mig = next((REPO / MIG).glob(f'{new}_gis_ldd_*.sql'))
    sha = hashlib.sha256(mig.read_bytes()).hexdigest()
    shas[new] = {'old_number': old, 'old_sha256': OLD_SHA[old], 'new_sha256': sha}
    for f in files:
        p = REPO / f
        t = p.read_bytes()
        if OLD_SHA[old].encode() in t:
            p.write_bytes(t.replace(OLD_SHA[old].encode(), sha.encode()))
            counts[f] = counts.get(f, 0) + t.count(OLD_SHA[old].encode())
print(json.dumps({'renames': RENAMES, 'replacements': counts, 'sha': shas}, indent=1))
