"""Final status lines and tag tables for the C32, C25-3 and C27-2 summaries (evidence copies)."""
import sys
sys.path.insert(0, r'<gis-w7-work>\c32')
from edit_helper import edit

D = sys.argv[1]

TAGS = """
| tag (annotated) | tag object | commit | เนื้อหา |
|---|---|---|---|
| `C25-3` | `5a02b90` | `0534d3f` | fix `8312946` + ชื่อเทสต์ภาษาไทยที่ใช้ถ่ายภาพ |
| `C27-2` | `af86133` | `55bef5b` | fix `e42a284` + เทสต์กันถอยหลังของแผงสถานะชุด |
| `C32` | `6428eaf` | `a33612f` | คำไทย 4 ขั้น และรหัสดิบในกล่องรายละเอียดทางเทคนิค · ภาพหลังแก้ทั้ง 4 ถ่ายจาก commit นี้ |

- push 2026-12-16 ด้วย `git push origin 07_11-chayakorn-c25 --tags` (ผู้ใช้อนุมัติในแชต) · `bcc2915..a33612f` · ไม่ force
- ก่อน push ตรวจแล้ว: tag ในเครื่อง 49 ตัวตรงกับ remote ทุกตัว (ชื่อและ object) · จึงมีแค่ 3 tag ใหม่นี้ที่ถูก push
- `ls-remote` หลัง push: `07_11-chayakorn-c25` = `a33612f` · `gis-unlock` = `44b7f82` (ไม่ได้แตะ) · `main` = `e158fce` (ไม่ได้แตะ)
- หลักฐานนี้ commit บน `14_18-chayakorn` (green-area-w5) แยก commit ต่องาน · hash ของ commit หลักฐานดูจาก `git log` ของบรานช์นั้น (เขียน hash ของ commit ลงในไฟล์ที่อยู่ใน commit เดียวกันไม่ได้)
"""

edit(D + r'\c32\c32-summary.md', [
    ("สถานะ: ข้อ 1 ทำเสร็จในเครื่อง 14 ธ.ค. 2569 · ข้อ 4–8 ทำเสร็จในเครื่อง 15 ธ.ค. 2569 · ปิดช่องโหว่ข้อ 5–8 และข้อ 3 ทำเสร็จในเครื่อง 15 ธ.ค. 2569 · **ยังไม่ commit หลักฐาน ยังไม่ push ยังไม่ติด tag** (prompt รอบนี้สั่งให้ยังไม่ push และยังไม่ติด tag · ใบงานให้ push และติด tag ตอนส่ง)\n",
     "สถานะ: **ส่งแล้ว 16 ธ.ค. 2569** · โค้ด push แล้วพร้อม tag `C32` → `a33612f` (ผู้ใช้ตรวจ `a33612f` และภาพหลังแก้ทั้ง 4 แล้วว่าผ่าน) · หลักฐาน commit และ push บน `14_18-chayakorn` · ข้อ 1 ทำ 14 ธ.ค. · ข้อ 3–8 ทำ 15–16 ธ.ค. (รอบ 4–6)\n" + TAGS),
    ("ภาพหลังแก้ที่ tag C32 ยังไม่ได้ถ่าย (ผู้ใช้จะตรวจรอบนี้ก่อน)", "ภาพหลังแก้ทั้ง 4 ถ่ายจาก `a33612f` = tag C32 (หัวข้อ \"รอบ 6\" และ `c32-after-notes.md`)"),
])

edit(D + r'\c25-3\c25-3-summary.md', [
    ("สถานะ: commit `8312946` ในเครื่อง บน `07_11-chayakorn-c25` (green-area-c17) · ยังไม่ push และยังไม่ติด tag (prompt รอบนี้สั่งให้ยังไม่ push และยังไม่ติด tag)\n",
     "สถานะ: **ส่งแล้ว 16 ธ.ค. 2569** · fix `8312946` และชื่อเทสต์ `0534d3f` push แล้วบน `07_11-chayakorn-c25` (green-area-c17) พร้อม tag `C25-3` → `0534d3f`\n" + TAGS + """
### ภาพ `screens/c25-3-test-message.png`
- 1115x401 · 51,919 B · SHA256 `1acc3077cae0f9cb5d5c5a5030800d184ae94da2012a95662e8dc307e60caa0b` (`screens/sha256.txt`)
- ภาพหน้าจอ terminal ตอนรัน `npx vitest run src/components/GisJobSetChanged.test.js --reporter=verbose` · ผ่าน 2/2 · เห็นชื่อเทสต์ข้อ 1 ที่มีข้อความไทยใหม่
- **ในภาพมีพาธของเครื่อง** (prompt ของ PowerShell และบรรทัด `RUN` แสดงพาธเต็มของ `<home>\\green-area-c17\\green-area-frontend` ซึ่งมีชื่อผู้ใช้เครื่องอยู่ด้วย) · ใบงานห้ามแต่งภาพ จึงไม่ได้ลบหรือเบลอ และบันทึกไว้ที่นี่แทน · ในภาพไม่มีอีเมลหรือ key
"""),
])

edit(D + r'\c27-2\c27-2-summary.md', [
    ("สถานะ: commit `e42a284` ในเครื่อง บน `07_11-chayakorn-c25` (green-area-c17) · ยังไม่ push และยังไม่ติด tag (prompt รอบนี้สั่งให้ยังไม่ push และยังไม่ติด tag)\n",
     "สถานะ: **ส่งแล้ว 16 ธ.ค. 2569** · fix `e42a284` และเทสต์กันถอยหลัง `55bef5b` push แล้วบน `07_11-chayakorn-c25` (green-area-c17) พร้อม tag `C27-2` → `55bef5b` · ข้อ 2 (โหลดแผงเองหลังอัปโหลด) ยังไม่แก้ เพราะเทสต์ probe ไม่ล้มบนโค้ดเดิม (ดูข้อ 2)\n" + TAGS + """
- ไฟล์ ZIP สังเคราะห์ (`synthetic/w1.zip` `w2.zip` `w3.zip`) ไม่ได้ commit ตามใบงาน · เก็บแค่ `synthetic/sha256.txt` และสคริปต์ที่สร้าง (`make_synthetic_c27_2.py`)
- `LddSetStatusReloadProbe.test.js` ในโฟลเดอร์นี้คือสำเนาของเทสต์ probe ที่ใช้รันก่อน/หลังแก้ (ตัวที่อยู่ใน repo โค้ดคือ commit `55bef5b`) · ใบงานไม่ได้ระบุไฟล์ .js · เก็บไว้เพราะ log ของ probe อ้างถึง และไม่มีข้อมูลส่วนตัว
"""),
])
print('ok')
