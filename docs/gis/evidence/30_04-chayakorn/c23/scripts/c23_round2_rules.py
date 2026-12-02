"""C23 round 2: apply the group leader's decisions (2 Dec 2569) to c23-ldd-rules.csv in place.

- proposed = exclude: W101 W102 W103 W201 W202 W203, A901-A905, U405, U406, U501, U502
- composite A405/A902 and A703/A902 = exclude (option A: any exclude part -> exclude; A902 is exclude)
- U101 U402 U403 U404 = neutral
- every other code keeps the round 1 proposal
The reason column names the code as printed in S01 plus the leader's decision; it is not attributed to S01.
Keeps the file's UTF-8 BOM, CRLF line endings and 10 columns.
Usage: python -I -B c23_round2_rules.py <c23-ldd-rules.csv>
"""
import csv
import io
import sys
from collections import Counter

sys.stdout.reconfigure(encoding='utf-8')

PHYSICAL = 'ปลูกไม่ได้ทางกายภาพ (หัวหน้าตัดสิน 2 ธ.ค. 2569)'
NOT_ADVISED = 'ไม่แนะนำเป็นจุดปลูก (หัวหน้าตัดสิน 2 ธ.ค. 2569)'
EXCLUDE_PHYSICAL = ['W101', 'W102', 'W103', 'W201', 'W202', 'W203',
                    'A901', 'A902', 'A903', 'A904', 'A905', 'U405', 'U406']
EXCLUDE_NOT_ADVISED = ['U501', 'U502']
EXCLUDE_COMPOSITE = ['A405/A902', 'A703/A902']
NEUTRAL = ['U101', 'U402', 'U403', 'U404']

path = sys.argv[1]
raw = open(path, 'rb').read()
assert raw.startswith(b'\xef\xbb\xbf') and raw.count(b'\r\n') == raw.count(b'\n')
rows = list(csv.DictReader(io.StringIO(raw[3:].decode('utf-8'), newline='')))
fields = list(rows[0])
by = {r['code']: r for r in rows}
before = {r['code']: r['proposed'] for r in rows}

for code in EXCLUDE_PHYSICAL + EXCLUDE_NOT_ADVISED:
    r = by[code]
    r['proposed'] = 'exclude'
    r['reason'] = f"{r['name_th']} ({code} ตามชื่อรหัสใน S01) · " + (PHYSICAL if code in EXCLUDE_PHYSICAL else NOT_ADVISED)
    r['source_ids'] = ''
for code in EXCLUDE_COMPOSITE:
    r = by[code]
    r['proposed'] = 'exclude'
    r['reason'] = f"รหัสผสม ทาง A (มีส่วนที่เป็น exclude → exclude): A902 สถานที่เพาะเลี้ยงปลา = exclude · {PHYSICAL}"
    r['source_ids'] = ''
for code in NEUTRAL:
    assert by[code]['proposed'] == 'neutral', code
for r in rows:
    r['changed'] = str(r['current'] != r['proposed'])

out = io.StringIO(newline='')
w = csv.DictWriter(out, fieldnames=fields, lineterminator='\r\n')
w.writeheader()
w.writerows(rows)
open(path, 'wb').write(b'\xef\xbb\xbf' + out.getvalue().encode('utf-8'))

print('round 2 proposed', dict(Counter(r['proposed'] for r in rows)), 'current', dict(Counter(r['current'] for r in rows)))
print('changed vs current', sum(r['changed'] == 'True' for r in rows))
for r in rows:
    if before[r['code']] != r['proposed']:
        print(f"  {r['code']}\tround1 {before[r['code']]} -> round2 {r['proposed']}\t{r['name_th']}")
