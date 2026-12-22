"""Run the five CI checks on the C36 working tree and keep one log per check.

Usage: python run_checks.py <work folder> <checkout> <venv python> [check ...]   (default: all)
The tree under test is written with its git tree id, so the logs still name the exact content before a commit exists.
pytest runs twice at the same time: on the Windows checkout (CRLF) and on an LF copy like the Linux CI.
ruff, eslint, build and both pytest runs go together; vitest runs alone because it has time limits.
"""
import datetime as dt, os, re, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor

WORK, REPO, PY = sys.argv[1:4]
sys.stdout.reconfigure(encoding='utf-8')
LOGS = os.path.join(WORK, 'c36', 'logs')
HERE = os.path.dirname(os.path.abspath(__file__))
ENV = {k: v for k, v in os.environ.items()
       if not re.match(r'(VITE_|GIS_|SUPABASE|GEE_|EE_|ADMIN_TOKEN|ALLOWED_ORIGINS)', k)}
ENV.update(PYTHONIOENCODING='utf-8', NO_COLOR='1', FORCE_COLOR='0')


def out(cmd, **kw):
    return subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, check=True, **kw).stdout.strip()


def tree_id():
    with tempfile.TemporaryDirectory() as tmp:          # a private index: the real one is not touched
        env = {**os.environ, 'GIT_INDEX_FILE': os.path.join(tmp, 'index')}
        out(['git', '-C', REPO, 'read-tree', 'HEAD'], env=env)
        subprocess.run(['git', '-C', REPO, 'add', '-A'], env=env, check=True, capture_output=True)
        return out(['git', '-C', REPO, 'write-tree'], env=env)


HEAD, TREE = out(['git', '-C', REPO, 'rev-parse', 'HEAD']), tree_id()
LF = os.path.join(WORK, 'lf-c36-' + TREE[:7])
if not os.path.isdir(LF):
    out([PY, '-I', os.path.join(WORK, 'c35', 'tools', 'export_lf.py'), REPO, TREE, LF])
VERS = [out('node --version'), out(f'"{PY}" --version'), out(f'"{PY}" -m ruff --version')]
BE, FE = 'green-area-backend', 'green-area-frontend'
CHECKS = {
    'ruff': (REPO, BE, 'ruff check .', f'"{PY}" -m ruff check .'),
    'eslint': (REPO, FE, 'npx eslint src --max-warnings 0', None),
    'build': (REPO, FE, 'npm run build', None),
    'pytest': (REPO, BE, 'pytest tests/ -v', f'"{PY}" -m pytest tests/ -v -p no:cacheprovider'),
    'pytest-lf': (LF, BE, 'pytest tests/ -v   (LF copy of the same tree, like the Linux CI)', f'"{PY}" -m pytest tests/ -v -p no:cacheprovider'),
    'vitest': (REPO, FE, 'npx vitest run', None),
}


def run(check):
    root, sub, shown, cmd = CHECKS[check]
    began = time.time()
    p = subprocess.run(cmd or shown, cwd=os.path.join(root, sub), shell=True, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    took = time.time() - began
    body = re.sub(r'\x1b\[[0-9;]*m', '', p.stdout.decode('utf-8', 'replace')).replace('\r\n', '\n')
    head = (f'# command : {shown}\n# base    : {HEAD} (tag C35)\n# tree    : {TREE}\n# python  : {VERS[1]} (CI 3.12) - {VERS[2]}\n'
            f'# node    : {VERS[0]} (CI 20)\n# system  : Windows, no .env, no GIS_*/VITE_* set, GIS_NATIVE_RUNTIME not set\n'
            f'# ended   : {dt.datetime.now().astimezone().isoformat(timespec="seconds")}, took {took:.0f} s\n# exit    : {p.returncode}\n\n')
    with open(os.path.join(LOGS, f'c36-{check}.log'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(head + body)
    tail = [line for line in body.split('\n') if re.search(r'( passed| failed|All checks|built in|Tests |Test Files|^FAILED)', line)]
    print(f'{check:10} exit {p.returncode} {took:4.0f} s  ' + ' | '.join(t.strip() for t in tail[-4:]), flush=True)


wanted = sys.argv[4:] or list(CHECKS)
print('tree', TREE)
with ThreadPoolExecutor(5) as pool:
    list(pool.map(run, [c for c in wanted if c != 'vitest']))
if 'vitest' in wanted:
    run('vitest')
if tree_id() != TREE:
    raise SystemExit('TREE_CHANGED_DURING_CHECKS')
