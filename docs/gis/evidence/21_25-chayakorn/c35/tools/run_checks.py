"""Run the five CI checks on the three C35 worktrees and keep one log per check.

Usage: python run_checks.py <work folder> <venv python>
ruff, eslint and build run together, then the three pytest runs together, then
vitest one worktree at a time (it already uses every core and has time limits).
"""
import datetime as dt
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

WORK, PY = sys.argv[1], sys.argv[2]
LOGS = os.path.join(WORK, 'c35', 'logs')
TREES = {'main': 'wt-main', 'c25': 'wt-c25', 'merge': 'wt-merge'}
BE, FE = 'green-area-backend', 'green-area-frontend'
CHECKS = {
    'ruff': (BE, 'ruff check .', f'"{PY}" -m ruff check .'),
    'pytest': (BE, 'pytest tests/ -v', f'"{PY}" -m pytest tests/ -v -p no:cacheprovider'),
    'vitest': (FE, 'npx vitest run', 'npx vitest run'),
    'eslint': (FE, 'npx eslint src --max-warnings 0', 'npx eslint src --max-warnings 0'),
    'build': (FE, 'npm run build', 'npm run build'),
}
ENV = {k: v for k, v in os.environ.items()
       if not re.match(r'(VITE_|GIS_|SUPABASE|GEE_|EE_|ADMIN_TOKEN|ALLOWED_ORIGINS)', k)}
ENV.update(PYTHONIOENCODING='utf-8', NO_COLOR='1', FORCE_COLOR='0')


def out(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, shell=True, capture_output=True, text=True).stdout.strip()


NODE, PYV, RUFF = out('node --version'), out(f'"{PY}" --version'), out(f'"{PY}" -m ruff --version')


def run(tree, check):
    sub, shown, cmd = CHECKS[check]
    root = os.path.join(WORK, TREES[tree])
    head = out('git rev-parse HEAD', root)
    dirty = out('git status --short', root) or 'clean'
    path = os.path.join(LOGS, f'c35-{tree}-{check}.log')
    began = time.time()
    p = subprocess.run(cmd, cwd=os.path.join(root, sub), shell=True, env=ENV,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    took = time.time() - began
    body = re.sub(r'\x1b\[[0-9;]*m', '', p.stdout.decode('utf-8', 'replace')).replace('\r\n', '\n')
    header = (f'# command : {shown}\n# run as  : {cmd}\n# cwd     : {TREES[tree]}/{sub}\n# HEAD    : {head} ({tree})\n'
              f'# tree    : {dirty}\n# python  : {PYV} (CI 3.12) - {RUFF}\n# node    : {NODE} (CI 20)\n'
              f'# system  : Windows, no .env, no GIS_*/VITE_* set, GIS_NATIVE_RUNTIME not set\n'
              f'# started : {dt.datetime.now().astimezone().isoformat(timespec="seconds")} minus {took:.0f} s\n'
              f'# exit    : {p.returncode}\n\n')
    header = header.replace(WORK, '<gis-w8-work>')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(header + body)
    print(f'{tree:6} {check:7} exit {p.returncode} {took:5.0f} s', flush=True)


with ThreadPoolExecutor(5) as pool:
    list(pool.map(lambda a: run(*a), [(t, c) for c in ('ruff', 'eslint', 'build') for t in TREES]))
with ThreadPoolExecutor(3) as pool:
    list(pool.map(lambda t: run(t, 'pytest'), TREES))
for t in TREES:
    run(t, 'vitest')
