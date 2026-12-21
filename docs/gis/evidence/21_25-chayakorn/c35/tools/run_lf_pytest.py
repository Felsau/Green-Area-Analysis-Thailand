"""Second pytest run for the CRLF failures: same command on the LF export of a commit.

Usage: python run_lf_pytest.py <work folder> <venv python>
"""
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

WORK, PY = sys.argv[1], sys.argv[2]
HEADS = {'c25': 'a33612f97f3ef9368ddcb9f2a35b58d2e3a64110', 'merge': '98379847dc25cfedcea8606950b365c8b819cc45'}
ENV = {k: v for k, v in os.environ.items()
       if not re.match(r'(VITE_|GIS_|SUPABASE|GEE_|EE_|ADMIN_TOKEN|ALLOWED_ORIGINS)', k)}
ENV.update(PYTHONIOENCODING='utf-8', NO_COLOR='1')
PYV = subprocess.run([PY, '--version'], capture_output=True, text=True).stdout.strip()


def run(tree):
    began = time.time()
    p = subprocess.run([PY, '-m', 'pytest', 'tests/', '-v', '-p', 'no:cacheprovider'], env=ENV,
                       cwd=os.path.join(WORK, f'lf-{tree}', 'green-area-backend'),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    took = time.time() - began
    head = (f'# command : pytest tests/ -v (second run, LF)\n# cwd     : lf-{tree}/green-area-backend\n'
            f'# HEAD    : {HEADS[tree]} ({tree}), files written from git blobs by tools/export_lf.py, so LF as on the Linux CI\n'
            f'# why     : the first run on the CRLF checkout failed 2 tests of test_source_integrity.py\n'
            f'# python  : {PYV} (CI 3.12)\n# node    : not used\n# took    : {took:.0f} s\n# exit    : {p.returncode}\n\n')
    with open(os.path.join(WORK, 'c35', 'logs', f'c35-{tree}-pytest-lf.log'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(head + p.stdout.decode('utf-8', 'replace').replace('\r\n', '\n'))
    print(f'{tree:6} pytest-lf exit {p.returncode} {took:5.0f} s', flush=True)


with ThreadPoolExecutor(2) as pool:
    list(pool.map(run, HEADS))
