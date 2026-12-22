"""Copy the C36 working files into the throw-away T0 clone (a checkout on a branch named gis-unlock, no remote).

Only copies. A file deleted in the source stops the script, so nothing is ever removed from the clone.
Usage: python sync_clone.py <source checkout> <clone>
"""
import shutil, subprocess, sys
from pathlib import Path
src, dst = Path(sys.argv[1]), Path(sys.argv[2])
git = lambda *a: subprocess.run(['git', '-C', str(src), *a], check=True, capture_output=True, text=True, encoding='utf-8').stdout.split('\0')[:-1]
files = sorted(set(git('diff', '--name-only', '-z', 'C35') + git('ls-files', '--others', '--exclude-standard', '-z')))
missing = [f for f in files if not (src / f).is_file()]
if missing:
    raise SystemExit('DELETED_IN_SOURCE ' + ', '.join(missing))
for f in files:
    (dst / f).parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(src / f, dst / f)
print('synced', len(files), 'files')
