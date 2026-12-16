import sys
sys.path.insert(0, r'<gis-w7-work>\c32')
from edit_helper import edit
B = """### ส่วน B: ภาพหลังแก้ใหม่ทั้ง 4 ภาพ (ถ่าย 22:04–22:06 จาก `a33612f`)
- gis-unlock ในเครื่องย้ายไป `a33612f` ชั่วคราว → proof-only ผ่าน (ledger_top 57 · ledger_source_match true) และ readiness ตรงทุกเงื่อนไข → เดโม (ผู้ใช้ตั้งรหัสผ่านและล็อกอินเอง) → viewport 760x900 · ข้อมูลและขั้นตอนเดียวกับรอบก่อน
- ตรวจข้อความในหน้าก่อนถ่ายทุกภาพ: ไม่พบอีเมล JWT/key · นอกกล่องเทคนิคไม่พบ "(Local)" "Sandbox" และชื่อคีย์/รหัสดิบ 12 แบบ
- SHA256: after-1 `fb97fde3…f9b5131a` (byte ตรงกับรอบ 5 เพราะหน้าแรกไม่เปลี่ยน) · after-2 `d98fecb2…5c6fd8`→ดู `screens/sha256.txt` · after-3 `32bdef53…5c6fd883` · after-4 `1975ac97…ec8fe831c` · ค่าเต็มอยู่ใน `screens/sha256.txt` (ตรวจซ้ำกับไฟล์ตรงทั้ง 4) และ `c32-after-notes.md`
- ผู้ใช้กด Ctrl+C ปิดเดโม: ledger และ profile เดิมไม่เปลี่ยนทั้งสองฐาน · source_unchanged · owned_workers_removed · cleanup_errors ว่าง · `docker ps -a` ไม่มีคอนเทนเนอร์ใหม่
- คืน gis-unlock: rev-parse `44b7f82` · ls-remote `44b7f82` · กลับไปที่ `07_11-chayakorn-c25` HEAD `a33612f` working tree สะอาด · ยังไม่ push 15 commit (`logs/c32-gis-unlock.log`)

### ส่วน C: ไฟล์หลักฐานใน green-area-w5 (ยังไม่ commit)
- `c31/c31-sources-todo.md`: แก้เป็น "ลิงก์นี้ผู้ช่วยหาจากเว็บแล้วใส่ไว้ใน prompt ไม่ได้มาจากใบงาน"
- `c29/c29-method.md`: working tree เป็น CRLF ใน index เป็น LF (`git ls-files --eol` = `i/lf w/crlf`) · `git diff --stat` ได้ 33 บรรทัด · ตอน commit ต้องดู `git diff --cached --stat` อีกครั้งว่าได้ราว 33 ไม่ใช่ 309 · ไม่ได้แก้ core.autocrlf (ยังเป็น true)

"""
edit(r'<gis-w7-work>\c32\c32-summary.md', [("### ข้อเสนอ (ยังไม่ทำ)\n", B + "### ข้อเสนอ (ยังไม่ทำ)\n")])
print('ok')
