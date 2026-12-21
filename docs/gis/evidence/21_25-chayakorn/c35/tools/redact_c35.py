"""Replace machine paths and e-mail-like strings with placeholders in an evidence copy (never the originals).

Usage: python -I redact_c35.py <evidence folder> <machine user name>
Works on bytes, so line endings and any non-UTF-8 log bytes are kept.
"""
import re, sys
from pathlib import Path
S = rb'(?:\\\\|\\|/)+'
HOME = rb'(?:[A-Za-z]:' + S + rb'|/[a-z]/)Users' + S + re.escape(sys.argv[2].encode())
NAMES = ['green-area-c17', 'green-area-w5', 'gis-w8-work', 'gis-w7-work', 'gis-w6-work', 'gis-w5-work']
RULES = [(re.compile(HOME + S + rb'gis-t0-runtime[A-Za-z0-9-]*', re.I), b'<t0-runtime>'),
         (re.compile(HOME + S + rb'Green-Area-Analysis-Thailand', re.I), b'<main-checkout>')]
RULES += [(re.compile(HOME + S + re.escape(n.encode()), re.I), b'<' + n.encode() + b'>') for n in NAMES]
RULES += [(re.compile(HOME, re.I), b'<home>'), (re.compile(rb'pytest-of-' + re.escape(sys.argv[2].encode())), b'pytest-of-<user>'),
          (re.compile(rb'[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[a-z]{2,}'), b'<test-email>')]
changed = 0
for p in sorted(Path(sys.argv[1]).rglob('*')):
    if p.is_file() and p.suffix != '.png':
        raw = new = p.read_bytes()
        for pat, rep in RULES:
            new = pat.sub(rep, new)
        if new != raw:
            p.write_bytes(new); changed += 1
print('files changed:', changed)
