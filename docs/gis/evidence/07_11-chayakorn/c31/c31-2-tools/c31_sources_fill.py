"""C31-2: fill SRC-01, SRC-02, SRC-07 in c31-sources.csv from the user's notes (gis-w7-work/c31-sources-notes.txt).

Only those three rows change. BOM, line endings and the CSV style of every other row stay as they were:
each new row is written with the same csv dialect, and the script first checks that this dialect
reproduces every untouched row byte for byte.
"""
import csv
import io
import sys

PATH = sys.argv[1]
raw = open(PATH, 'rb').read()
bom = raw.startswith(b'\xef\xbb\xbf')
text = raw.decode('utf-8-sig')
newline = '\r\n' if '\r\n' in text else '\n'
lines = text.split(newline)
assert lines[-1] == '', 'file must end with a newline'
lines = lines[:-1]


def dump(row):
    buf = io.StringIO()
    csv.writer(buf, lineterminator='').writerow(row)
    return buf.getvalue()


header = next(csv.reader([lines[0]]))
rows = {}
for i, line in enumerate(lines[1:], start=1):
    row = next(csv.reader([line]))
    assert dump(row) == line, f'dialect does not reproduce line {i + 1}'
    rows[row[0]] = (i, dict(zip(header, row)))

PDF = 'http://www.fao.org/3/I8661EN/i8661en.pdf'
OPENED = 'yes · 16 ธ.ค. 2569'
NEW = {
    'SRC-01': {
        'url_if_known': PDF,
        'opened_by_human': OPENED,
        'verified_page': 'หน้าเอกสาร 4 (หัวข้อ 1a FOREST · Explanatory notes ข้อ 7 และ 10)',
        'quote': '(ข้อ 7) "Includes rubber-wood, cork oak and Christmas tree plantations." · '
                 '(ข้อ 10) "Excludes tree stands in agricultural production systems, such as fruit tree plantations, '
                 'oil palm plantations, olive orchards and agroforestry systems when crops are grown under tree cover."',
        'human_note': 'นิยาม Forest ของ FAO รวมสวนยาง (rubber-wood plantations) เป็นป่า แต่ไม่รวมสวนผลไม้ สวนปาล์มน้ำมัน '
                      'และวนเกษตรที่ปลูกพืชใต้ร่มไม้',
    },
    'SRC-02': {
        'url_if_known': PDF,
        'opened_by_human': OPENED,
        'verified_page': 'หน้าเอกสาร 5 (หัวข้อ 1b PLANTED FOREST) และ 8 (หัวข้อ 1f OTHER LAND WITH TREE COVER · Explanatory notes ข้อ 2)',
        'quote': '(หน้า 5) "Forest predominantly composed of trees established through planting and/or deliberate seeding." · '
                 '(หน้า 8 ข้อ 2) "Specifically includes: palms (oil, coconut, dates, etc), tree orchards (fruit, nuts, olive, etc), '
                 'agroforestry and trees in urban settings."',
        'human_note': 'ปาล์มน้ำมัน สวนผลไม้ และวนเกษตร จัดอยู่ใน Other land with tree cover (ไม่ใช่ป่า) · หัวข้อ Planted forest '
                      'ไม่ได้เอ่ยถึงสวนยางโดยตรง การบอกว่าสวนยางเป็น planted forest จึงเป็นการตีความ (สวนยางนับเป็น Forest '
                      'ตาม SRC-01 ข้อ 7 และเกิดจากการปลูก)',
    },
    'SRC-07': {
        'url_if_known': 'https://e-library.ldd.go.th/library/flip/bib11030f/files/basic-html/page175.html (หมวด A แถว A3/A4) · '
                        'page180.html (หมวด F)',
        'where_to_look': 'flipbook P.175 (หน้าพิมพ์ 144) หมวด A แถว A3/A4 (A302 ยางพารา · A303 ปาล์มน้ำมัน · A311 ไม้ชายเลน · '
                         'หมวด A เริ่มที่หน้าพิมพ์ 143 = P.174 ซึ่งมีแค่ A1, A2) · P.180 (หน้าพิมพ์ 149) หมวด F',
        'opened_by_human': OPENED,
        'verified_page': 'หน้าเอกสาร 144 (แถว A3, A4 · flipbook page175.html) และ 149 (หมวด F · flipbook page180.html)',
        'quote': '(หน้า 144) "A3 ไม้ยืนต้น Perennial · A302 ยางพารา Para rubber · A303 ปาล์มน้ำมัน Oil palm · '
                 'A311 ไม้ชายเลน Mangrove · A4 ไม้ผล Orchard" · (หน้า 149) "F5 ป่าปลูก Forest Plantation · F6 วนเกษตร Agro-forestry"',
        'human_note': 'ยืนยันรหัส LDD: A302 = ยางพารา, A303 = ปาล์มน้ำมัน, A311 = ไม้ชายเลน (อยู่ในหมวด A3 ไม้ยืนต้น), F5 = ป่าปลูก, '
                      'F6 = วนเกษตร · หมวด A เริ่มที่หน้าพิมพ์ 143 (flipbook page174.html มีแค่ A1, A2) ส่วนแถว A3/A4 ที่ใช้ใน C31 '
                      'อยู่หน้าพิมพ์ 144 (page175.html)',
    },
}
assert NEW['SRC-01']['human_note'] != NEW['SRC-02']['human_note']
for sid, changes in NEW.items():
    i, row = rows[sid]
    for key, value in changes.items():
        assert key in header, key
        row[key] = value
    lines[i] = dump([row[h] for h in header])

out = newline.join(lines) + newline
open(PATH, 'wb').write((b'\xef\xbb\xbf' if bom else b'') + out.encode('utf-8'))
print(f'bom={bom} newline={newline!r} rows={len(lines) - 1} changed={list(NEW)}')
