"""Round 2 (C35-2): the five CI checks again on the merge commit that includes main 4454304.

Usage: python run_checks_round2.py <work folder> <venv python> <commit>
Same commands, environment and worktree as run_checks.py. pytest runs twice: on the
Windows checkout (CRLF) and on the LF copy lf-merge2 written by export_lf.py.
vitest runs last and alone because it has time limits.
"""
import datetime as dt
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

WORK, PY, COMMIT = sys.argv[1], sys.argv[2], sys.argv[3]
LOGS = os.path.join(WORK, 'c35', 'logs')
BE, FE = 'green-area-backend', 'green-area-frontend'
PYTEST = f'"{PY}" -m pytest tests/ -v -p no:cacheprovider'
CHECKS = {
    'ruff': ('wt-merge', BE, 'ruff check .', f'"{PY}" -m ruff check .'),
    'eslint': ('wt-merge', FE, 'npx eslint src --max-warnings 0', 'npx eslint src --max-warnings 0'),
    'build': ('wt-merge', FE, 'npm run build', 'npm run build'),
    'pytest': ('wt-merge', BE, 'pytest tests/ -v', PYTEST),
    'pytest-lf': ('lf-merge2', BE, 'pytest tests/ -v (LF copy of the same commit)', PYTEST),
    'vitest': ('wt-merge', FE, 'npx vitest run', 'npx vitest run'),
}
ENV = {k: v for k, v in os.environ.items()
       if not re.match(r'(VITE_|GIS_|SUPABASE|GEE_|EE_|ADMIN_TOKEN|ALLOWED_ORIGINS)', k)}
ENV.update(PYTHONIOENCODING='utf-8', NO_COLOR='1', FORCE_COLOR='0')


def out(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, shell=True, capture_output=True, text=True).stdout.strip()


NODE, PYV, RUFF = out('node --version'), out(f'"{PY}" --version'), out(f'"{PY}" -m ruff --version')
assert out('git rev-parse HEAD', os.path.join(WORK, 'wt-merge')) == COMMIT


def run(check):
    tree, sub, shown, cmd = CHECKS[check]
    root = os.path.join(WORK, tree)
    state = ('LF files written from git blobs by tools/export_lf.py' if tree.startswith('lf-')
             else out('git status --short', root) or 'clean')
    began = time.time()
    p = subprocess.run(cmd, cwd=os.path.join(root, sub), shell=True, env=ENV,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    took = time.time() - began
    body = re.sub(r'\x1b\[[0-9;]*m', '', p.stdout.decode('utf-8', 'replace')).replace('\r\n', '\n')
    header = (f'# round   : 2 (C35-2)\n# command : {shown}\n# run as  : {cmd}\n# cwd     : {tree}/{sub}\n'
              f'# HEAD    : {COMMIT} (merge)\n# tree    : {state}\n# python  : {PYV} (CI 3.12) - {RUFF}\n'
              f'# node    : {NODE} (CI 20)\n'
              f'# system  : Windows, no .env, no GIS_*/VITE_* set, GIS_NATIVE_RUNTIME not set\n'
              f'# started : {dt.datetime.now().astimezone().isoformat(timespec="seconds")} minus {took:.0f} s\n'
              f'# exit    : {p.returncode}\n\n').replace(WORK, '<gis-w8-work>')
    with open(os.path.join(LOGS, f'c35-2-merge-{check}.log'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(header + body)
    print(f'{check:10} exit {p.returncode} {took:5.0f} s', flush=True)


for group in (('ruff', 'eslint', 'build'), ('pytest', 'pytest-lf'), ('vitest',)):
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(run, group))
