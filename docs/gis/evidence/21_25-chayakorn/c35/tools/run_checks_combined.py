"""Five checks on a local-only merge of C35-2, C36 and C37 (nothing pushed, no branch).

Usage: python run_checks_combined.py <work folder> <venv python> <commit>
The commit is made in the detached worktree wt-combined: git merge --no-ff C36, then C37, on top of C35-2.
Its hash changes when the merge is repeated; the tree hash does not. pytest runs on the LF copy lf-combined
written by export_lf.py. ruff, eslint and build run together, then pytest, then vitest alone.
"""
import datetime as dt
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

WORK, PY, COMMIT = sys.argv[1:4]
BE, FE = 'green-area-backend', 'green-area-frontend'
CHECKS = {
    'ruff': ('wt-combined', BE, 'ruff check .', f'"{PY}" -m ruff check .'),
    'eslint': ('wt-combined', FE, 'npx eslint src --max-warnings 0', 'npx eslint src --max-warnings 0'),
    'build': ('wt-combined', FE, 'npm run build', 'npm run build'),
    'pytest-lf': ('lf-combined', BE, 'pytest tests/ -v (LF copy)', f'"{PY}" -m pytest tests/ -v -p no:cacheprovider'),
    'vitest': ('wt-combined', FE, 'npx vitest run', 'npx vitest run'),
}
ENV = {k: v for k, v in os.environ.items()
       if not re.match(r'(VITE_|GIS_|SUPABASE|GEE_|EE_|ADMIN_TOKEN|ALLOWED_ORIGINS)', k)}
ENV.update(PYTHONIOENCODING='utf-8', NO_COLOR='1', FORCE_COLOR='0')


def out(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, shell=True, capture_output=True, text=True).stdout.strip()


ROOT = os.path.join(WORK, 'wt-combined')
assert out('git rev-parse HEAD', ROOT) == COMMIT
TREE = out('git rev-parse "HEAD^{tree}"', ROOT)
NODE, PYV, RUFF = out('node --version'), out(f'"{PY}" --version'), out(f'"{PY}" -m ruff --version')


def run(check):
    tree, sub, shown, cmd = CHECKS[check]
    state = ('LF files written from git blobs by tools/export_lf.py' if tree.startswith('lf-')
             else out('git status --short', ROOT) or 'clean')
    began = time.time()
    p = subprocess.run(cmd, cwd=os.path.join(WORK, tree, sub), shell=True, env=ENV,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    took = time.time() - began
    body = re.sub(r'\x1b\[[0-9;]*m', '', p.stdout.decode('utf-8', 'replace')).replace('\r\n', '\n')
    head = (f'# round   : combined C35-2 + C36 + C37, local test only\n# command : {shown}\n# run as  : {cmd}\n'
            f'# cwd     : {tree}/{sub}\n# HEAD    : {COMMIT} (tree {TREE})\n# tree    : {state}\n'
            f'# python  : {PYV} (CI 3.12) - {RUFF}\n# node    : {NODE} (CI 20)\n'
            f'# system  : Windows, no .env, no GIS_*/VITE_* set, GIS_NATIVE_RUNTIME not set\n'
            f'# started : {dt.datetime.now().astimezone().isoformat(timespec="seconds")} minus {took:.0f} s\n'
            f'# exit    : {p.returncode}\n\n').replace(WORK, '<gis-w8-work>')
    with open(os.path.join(WORK, 'c35', 'logs', f'c35-4-combined-{check}.log'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(head + body)
    print(f'{check:10} exit {p.returncode} {took:4.0f} s',
          *re.findall(r'^(?:\s+(?:Test Files|Tests)\s+.*|=+ .*(?:passed|failed).* =+)$', body, re.M), flush=True)


for group in (('ruff', 'eslint', 'build'), ('pytest-lf',), ('vitest',)):
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(run, group))
