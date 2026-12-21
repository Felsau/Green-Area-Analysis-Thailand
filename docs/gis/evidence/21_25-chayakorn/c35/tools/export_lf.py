"""Write every file of a commit with the exact bytes stored in git (LF), like the Linux CI checkout.

Usage: python -I export_lf.py <repo> <commit> <new empty folder>
core.autocrlf is not read or changed: the bytes come from `git cat-file --batch`.
"""
import os
import subprocess
import sys

repo, commit, dest = sys.argv[1:4]
os.makedirs(dest)
rows = subprocess.run(['git', '-C', repo, 'ls-tree', '-rz', commit], check=True, capture_output=True).stdout.split(b'\0')[:-1]
files = [(r.split(b'\t', 1)[0].split()[2], r.split(b'\t', 1)[1].decode('utf-8')) for r in rows]
data = subprocess.run(['git', '-C', repo, 'cat-file', '--batch'], input=b'\n'.join(s for s, _ in files) + b'\n',
                      check=True, capture_output=True).stdout
pos = 0
for sha, name in files:
    end = data.index(b'\n', pos)
    got, kind, size = data[pos:end].split()
    assert got == sha and kind == b'blob', name
    path = os.path.join(dest, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data[end + 1:end + 1 + int(size)])
    pos = end + 1 + int(size) + 1
print(commit[:7], len(files), 'files ->', os.path.basename(dest))
