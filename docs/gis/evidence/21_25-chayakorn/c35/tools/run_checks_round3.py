"""Round 3 (C35-2): eslint, build and three full vitest runs on the commit that fixes the test race.

Usage: python run_checks_round3.py <work folder> <commit>
Same commands, environment and worktree as run_checks_round2.py. eslint and build run together, then vitest three
times, one run at a time because it uses every core. ruff and pytest are not repeated here: the commit changes two
frontend test files and no backend file; CI runs them.
"""
import datetime as dt
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

WORK, COMMIT = sys.argv[1], sys.argv[2]
ROOT = os.path.join(WORK, 'wt-merge')
ENV = {k: v for k, v in os.environ.items()
       if not re.match(r'(VITE_|GIS_|SUPABASE|GEE_|EE_|ADMIN_TOKEN|ALLOWED_ORIGINS)', k)}
ENV.update(NO_COLOR='1', FORCE_COLOR='0')


def out(cmd):
    return subprocess.run(cmd, cwd=ROOT, shell=True, capture_output=True, text=True).stdout.strip()


assert out('git rev-parse HEAD') == COMMIT
NODE = out('node --version')


def run(job):
    name, cmd = job
    state, began = out('git status --short') or 'clean', time.time()
    p = subprocess.run(cmd, cwd=os.path.join(ROOT, 'green-area-frontend'), shell=True, env=ENV,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    took = time.time() - began
    body = re.sub(r'\x1b\[[0-9;]*m', '', p.stdout.decode('utf-8', 'replace')).replace('\r\n', '\n')
    head = (f'# round   : 3 (C35-2, test fix)\n# command : {cmd}\n# cwd     : wt-merge/green-area-frontend\n'
            f'# HEAD    : {COMMIT} (merge)\n# tree    : {state}\n# node    : {NODE} (CI 20)\n'
            f'# system  : Windows, no .env, no GIS_*/VITE_* set\n'
            f'# started : {dt.datetime.now().astimezone().isoformat(timespec="seconds")} minus {took:.0f} s\n'
            f'# exit    : {p.returncode}\n\n')
    with open(os.path.join(WORK, 'c35', 'logs', f'c35-3-merge-{name}.log'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(head + body)
    print(f'{name:12} exit {p.returncode} {took:4.0f} s', *re.findall(r'^\s+(?:Test Files|Tests)\s+(.*)$', body, re.M), flush=True)


with ThreadPoolExecutor(2) as pool:
    list(pool.map(run, [('eslint', 'npx eslint src --max-warnings 0'), ('build', 'npm run build')]))
for n in (1, 2, 3):
    run((f'vitest-run{n}', 'npx vitest run'))
