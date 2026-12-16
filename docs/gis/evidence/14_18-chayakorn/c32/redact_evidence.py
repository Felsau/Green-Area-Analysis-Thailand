"""Replace machine paths with placeholders in the evidence copies (never the originals).

Usage: python -I redact_evidence.py <evidence folder> <machine user name>
Only text files are changed; bytes other than the matched paths are kept (line endings, BOM).
"""
import re
import sys
from pathlib import Path

HOME = r'[A-Za-z]:(?:\\\\|\\|/)+Users(?:\\\\|\\|/)+' + re.escape(sys.argv[2])
SEP = r'(?:\\\\|\\|/)+'
NAMES = {
    'green-area-c17': '<green-area-c17>',
    'Green-Area-Analysis-Thailand': '<main-checkout>',
    'gis-w7-work': '<gis-w7-work>',
    'gis-w6-work': '<gis-w6-work>',
    'gis-w5-work': '<gis-w5-work>',
    'green-area-w5': '<green-area-w5>',
}
RULES = [(re.compile(HOME + SEP + re.escape(name), re.I), placeholder) for name, placeholder in NAMES.items()]
RULES.append((re.compile(HOME, re.I), '<home>'))

root = Path(sys.argv[1])
changed = 0
for path in sorted(root.rglob('*')):
    if not path.is_file() or path.suffix.lower() in {'.png', '.zip'}:
        continue
    raw = path.read_bytes()
    text = raw.decode('utf-8')
    new = text
    for pattern, placeholder in RULES:
        new = pattern.sub(placeholder, new)
    if new != text:
        path.write_bytes(new.encode('utf-8'))
        changed += 1
print(f'files changed: {changed}')
