"""C23: one row per LDD land-use code (ldd_codes_v2.json at 7501cc8) with the current planting rule
(ldd_planting.classify_code at 81b64b0, branch ldd-recommend) and a proposed rule that only moves away from
"neutral" when an opened source supports it. No source -> neutral + "ไม่มีแหล่งอ้างอิง".
Composite codes (A303/A405 ...) are combined with the CURRENT cautious rule (any exclude -> exclude, else any
prefer -> prefer) applied to the proposed part results; the alternative is discussed in the summary.
Usage: python -I -B c23_build.py <ldd_codes_v2.json> <ldd_planting.py> <out_rules.csv> <out_sources.csv>
"""
import csv
import importlib.util
import json
import sys
from collections import Counter

codes = json.load(open(sys.argv[1], encoding='utf-8'))['codes']
spec = importlib.util.spec_from_file_location('ldd_planting', sys.argv[2])
cur = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cur)

NO_SOURCE = 'ไม่มีแหล่งอ้างอิง'


def propose_part(code):
    name = codes[code][1] if code in codes else ''
    if code == 'U401':
        return 'exclude', 'สนามบิน: ปลูกไม้ยืนต้นในเขตปลอดภัยในการเดินอากาศต้องขออนุญาต กพท. (S03) · ไม่ได้ห้ามเด็ดขาด จึงตัดไว้ก่อน', 'S01;S03'
    if code in ('U405', 'U406'):
        return ('neutral', 'ถนน/ทางรถไฟ: พ.ร.บ.ทางหลวงห้ามสร้างอาคารหรือสิ่งอื่นในเขตทางหลวงโดยไม่ได้รับอนุญาต แต่ไม่ได้ระบุการปลูกต้นไม้ (S04 · ตีความ) '
                'ส่วน สผ. นับริมทางและเขตทางรถไฟเป็นพื้นที่สีเขียว (S02) จึงไม่มีแหล่งที่ห้ามโดยตรง', 'S01;S02;S04')
    if code.startswith('F'):
        return 'exclude', 'ป่าไม้: ในเขตป่าสงวนแห่งชาติห้ามยึดถือครอบครองทำประโยชน์โดยไม่ได้รับอนุญาต (S05) · ตีความ เพราะรหัส F บอกสภาพป่า ไม่ได้บอกว่าอยู่ในเขตป่าสงวน', 'S05'
    if code in ('M101', 'M102'):
        return 'prefer', 'ทุ่งหญ้า/ไม้ละเมาะ: LDD ใช้ M101 กับพื้นที่เกษตรที่ปล่อยทิ้งร้างนานจนเป็นหญ้า (S01) และ สผ. นับพื้นที่ปล่อยรกร้างเป็นพื้นที่สีเขียว (S02 · ตีความ)', 'S01;S02'
    if 'ร้าง' in name or code == 'M300':
        return 'prefer', 'พื้นที่ร้างตามชื่อรหัสของ LDD (S01) และ สผ. นับพื้นที่ปล่อยรกร้าง/รอการพัฒนาเป็นพื้นที่สีเขียว (S02 · ตีความ)', 'S01;S02'
    return 'neutral', NO_SOURCE, ''


def propose(code):
    parts = cur.split_code(code)
    got = [propose_part(p) for p in parts]
    results = {g[0] for g in got}
    rule = 'exclude' if 'exclude' in results else ('prefer' if 'prefer' in results else 'neutral')
    if len(parts) == 1:
        return got[0]
    reasons = ' | '.join(f'{p}: {g[0]}' for p, g in zip(parts, got))
    srcs = ';'.join(sorted({s for g in got for s in g[2].split(';') if s}))
    return rule, 'รหัสผสม ใช้กติการะวังไว้ก่อนแบบปัจจุบันกับผลเสนอของแต่ละส่วน (' + reasons + ')', srcs


rows = []
for code in sorted(codes):
    now = cur.classify_code(code)
    rule, reason, src = propose(code)
    rows.append({'code': code, 'name_th': codes[code][1], 'name_en': codes[code][2], 'main_class': codes[code][0],
                 'composite': '/' in code, 'current': now, 'proposed': rule, 'changed': now != rule,
                 'reason': reason, 'source_ids': src})
with open(sys.argv[3], 'w', encoding='utf-8-sig', newline='') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

D = '2026-12-01'
sources = [
    ['S01', 'รายงานสภาพการใช้ที่ดิน 2566 (ตารางผนวกที่ 1 การจำแนกการใช้ประโยชน์ที่ดิน (Land Use Classification))',
     'กลุ่มวิเคราะห์สภาพการใช้ที่ดิน กองนโยบายและแผนการใช้ที่ดิน กรมพัฒนาที่ดิน (เอกสารวิชาการเลขที่ 01/02/2566)', '2566',
     'https://e-library.ldd.go.th/library/flip/bib11030f/files/basic-html/page181.html', D,
     'P.173 (หน้าพิมพ์ 142) U · P.174 (143) A · P.180 (149) F/W/M · P.181 (150) M4–M7 และหมายเหตุ 2',
     'M405 พื้นที่ถม Landfill', ''],
    ['S02', 'แนวทางปฏิบัติงานเพื่อขับเคลื่อนการจัดการพื้นที่สีเขียวอย่างยั่งยืน ระยะที่ ๒ (พ.ศ. ๒๕๖๖ - ๒๕๗๐)',
     'สำนักงานนโยบายและแผนทรัพยากรธรรมชาติและสิ่งแวดล้อม', '2565',
     'https://www.onep.go.th/ebook/eurban/eurban-publication-20230322-1.pdf', D, '๓.๑.๒ ประเภทพื้นที่สีเขียว (หน้าพิมพ์ -4- ถึง -5-)',
     'พื้นที่สีเขียวที่ยังไม่มีการใช้ประโยชน์หรือรอการพัฒนา อาทิ พื้นที่สีเขียว ที่ปล่อยรกร้าง', ''],
    ['S03', 'แบบหนังสืออนุญาตแนบท้ายประกาศสำนักงานการบินพลเรือนแห่งประเทศไทย เรื่อง แบบหนังสืออนุญาตให้ก่อสร้างหรือแก้ไข เปลี่ยนแปลง อาคารหรือสิ่งปลูกสร้างอย่างอื่น หรือปลูกต้นไม้ยืนต้นภายในเขตปลอดภัยในการเดินอากาศบริเวณใกล้เคียงสนามบิน พ.ศ. 2564',
     'สำนักงานการบินพลเรือนแห่งประเทศไทย', '2564',
     'https://www.caat.or.th/wp-content/uploads/2021/09/แบบหนังสืออนุญาตให้ก่อสร้างหรือแก้ไขเปลี่ยนแปลงอาคารฯ.pdf', D, 'หน้าแรกของแบบหนังสืออนุญาต',
     'หรือปลูกต้นไม้ยืนต้นภายในเขตปลอดภัยในการเดินอากาศบริเวณใกล้เคียงสนามบิน', ''],
    ['S04', 'พระราชบัญญัติทางหลวง พ.ศ. ๒๕๓๕', 'สำนักงานคณะกรรมการกฤษฎีกา (ไฟล์บน tlpm.go.th)', '2535',
     'https://www.tlpm.go.th/wp-content/uploads/2025/05/พระราชบัญญัติทางหลวง-พ.ศ.-2535.pdf', D, 'มาตรา ๔๗',
     'ห้ามมิให้ผู้ใดสร้างอาคารหรือสิ่งอื่นใดในเขตทางหลวง หรือรุกล้ำเข้าไปในเขตทางหลวง เว้นแต่ได้รับอนุญาตเป็นหนังสือ', ''],
    ['S05', 'พระราชบัญญัติป่าสงวนแห่งชาติ พ.ศ. ๒๕๐๗', 'สำนักงานคณะกรรมการกฤษฎีกา (ไฟล์บน dsi.go.th)', '2507',
     'https://www.dsi.go.th/Upload/e818b9dc3926cece2792f27839b26ca3.pdf', D, 'มาตรา ๑๔ (เลขหน้ายังไม่ได้ยืนยัน)',
     'ห้ามมิให้บุคคลใดยึดถือครอบครองทำประโยชน์หรืออยู่อาศัยในที่ดิน ก่อสร้าง แผ้วถาง เผาป่า ทำไม้ เก็บหาของป่า', ''],
]
with open(sys.argv[4], 'w', encoding='utf-8-sig', newline='') as fh:
    w = csv.writer(fh)
    w.writerow(['source_id', 'title', 'author_or_org', 'year', 'url_or_doi', 'accessed_date', 'page_or_section', 'quote_verbatim', 'opened_by_human'])
    w.writerows(sources)

print('codes', len(rows), 'composite', sum(r['composite'] for r in rows))
print('current', dict(Counter(r['current'] for r in rows)), 'proposed', dict(Counter(r['proposed'] for r in rows)))
print('changed', sum(r['changed'] for r in rows), dict(Counter((r['current'], r['proposed']) for r in rows if r['changed'])))
for r in rows:
    if r['changed']:
        print(f"  {r['code']}\t{r['current']} -> {r['proposed']}\t{r['name_th']}")
