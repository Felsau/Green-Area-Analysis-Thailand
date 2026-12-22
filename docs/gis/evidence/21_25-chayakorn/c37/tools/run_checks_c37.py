"""Run the three frontend checks on a clean checkout of one commit and keep one log per check.

Usage: python run_checks_c37.py <checkout> <log folder> <expected commit> [check ...]   (default: all three)
Refuses to start if HEAD is not that commit or the checkout has changes, and checks again at the end.
eslint and build go together; vitest runs alone because it has time limits.
"""
import datetime as dt, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

REPO, LOGS, WANT = sys.argv[1:4]
WANTED = sys.argv[4:] or ['eslint', 'build', 'vitest']
sys.stdout.reconfigure(encoding='utf-8')
ENV = {k: v for k, v in os.environ.items() if not re.match(r'(VITE_|GIS_|SUPABASE|GEE_|EE_)', k)}
ENV.update(NO_COLOR='1', FORCE_COLOR='0')
git = lambda *a: subprocess.run(['git', '-C', REPO, *a], capture_output=True, text=True, check=True).stdout.strip()


def state():
    if git('rev-parse', 'HEAD') != git('rev-parse', WANT + '^{commit}') or git('status', '--porcelain'):
        raise SystemExit('NOT_A_CLEAN_CHECKOUT_OF_THE_COMMIT')


def run(item):
    name, command = item
    began = time.time()
    p = subprocess.run(command, cwd=os.path.join(REPO, 'green-area-frontend'), shell=True, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    body = re.sub(r'\x1b\[[0-9;]*m', '', p.stdout.decode('utf-8', 'replace')).replace('\r\n', '\n')
    head = (f'# command : {command}\n# commit  : {HEAD}\n# tree    : {TREE}\n# checkout: clean before and after\n# node    : {NODE}\n'
            f'# ended   : {dt.datetime.now().astimezone().isoformat(timespec="seconds")}, took {time.time() - began:.0f} s\n# exit    : {p.returncode}\n\n')
    with open(os.path.join(LOGS, f'c37-{name}.log'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(head + body)
    tail = [x.strip() for x in body.split('\n') if re.search(r'(built in|Tests  |Test Files|^ FAIL)', x)]
    print(f'{name:7} exit {p.returncode} {time.time() - began:4.0f} s  ' + ' | '.join(tail[-4:]), flush=True)


state()
HEAD, TREE = git('rev-parse', 'HEAD'), git('rev-parse', 'HEAD^{tree}')
NODE = subprocess.run('node --version', shell=True, capture_output=True, text=True).stdout.strip()
print('commit', HEAD)
with ThreadPoolExecutor(2) as pool:
    list(pool.map(run, [c for c in [('eslint', 'npx eslint src --max-warnings 0'), ('build', 'npm run build')] if c[0] in WANTED]))
if 'vitest' in WANTED:
    run(('vitest', 'npx vitest run'))
state()
