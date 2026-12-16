p = r'<gis-w6-work>\PROGRESS.md'
raw = open(p, 'rb').read()
nl = b'\r\n' if b'\r\n' in raw else b'\n'
text = """
## 2026-12-15/16 W7 รอบ 5 (Local ที่ผู้ใช้เห็น + ภาพหลังแก้ C32 + C29-2/C31-2)
- 97708f2 ส่วน A: "(Local)" / "Local Sandbox" → "ใช้ทดสอบในเครื่องเท่านั้น" · เทสต์ (ค) ล้ม 5/7 บน a87c28d ผ่าน 7/7 · vitest 499/499 · backend 2,322/81/2 (CRLF)
- ส่วน B: token gateway ของ T0 หมดอายุ 15 ธ.ค. 21:16 → ผู้ใช้อนุมัติต่ออายุ (ถึง 23 ธ.ค. 00:30 · ไม่แตะฐาน) · ภาพหลังแก้ 4 ภาพ + c32-after-notes.md (เลย์เอาต์ผิดปกติ 7 ข้อ) · C27-2 หน่วง 0.5–6 วิ แผงขึ้นเองแต่ช้า ~10 วิ · gis-unlock คืน 44b7f82 (rev-parse = ls-remote) · unpushed 14
- ส่วน C (green-area-w5 บน 14_18-chayakorn · ยังไม่ commit รอผู้ใช้ตรวจ): C31 ช่วง 29.0–31.0% หลัก 6/2/3 FAO 0/1/10 (c31_band.py + เทสต์ 37 ผ่าน) · C29 หัว 18.7% · c31-sources-todo.md · ภาพ md 7 ภาพ
- ไม่ push ไม่ tag
"""
open(p, 'ab').write(text.replace('\n', nl.decode()).encode('utf-8'))
print('ok')
