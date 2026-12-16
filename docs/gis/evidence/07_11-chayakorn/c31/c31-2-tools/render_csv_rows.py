"""Render chosen rows and columns of a CSV as an HTML table for a screenshot (values are not changed).

Usage: python -I render_csv_rows.py IN.csv OUT.html ID[,ID...] COL[,COL...]
"""
import csv
import html
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_md import CSS  # noqa: E402

src, dst, ids, cols = sys.argv[1], sys.argv[2], sys.argv[3].split(','), sys.argv[4].split(',')
with open(src, encoding='utf-8-sig', newline='') as f:
    rows = [r for r in csv.DictReader(f) if r['id'] in ids]
name = src.replace('\\', '/').rsplit('/', 1)[-1]
head = ''.join(f'<th>{html.escape(c)}</th>' for c in cols)
body = ''.join('<tr>' + ''.join(f'<td>{html.escape(r[c])}</td>' for c in cols) + '</tr>' for r in rows)
page = (f'<!DOCTYPE html><html lang="th"><head><meta charset="utf-8"><title>{html.escape(name)}</title>'
        f'<style>{CSS} body{{max-width:none}} td{{font-size:13px}}</style></head><body>\n'
        f'<h2>{html.escape(name)} · แถวที่กรอกแล้ว ({html.escape(", ".join(ids))})</h2>\n'
        f'<p>คอลัมน์: {html.escape(", ".join(cols))} · ค่าในตารางมาจากไฟล์ csv ตรงตัว</p>\n'
        f'<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>\n</body></html>\n')
with open(dst, 'w', encoding='utf-8') as f:
    f.write(page)
print(len(rows), 'rows')
