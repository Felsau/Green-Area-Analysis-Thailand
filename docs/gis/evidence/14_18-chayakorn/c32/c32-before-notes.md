# C32 · ภาพ "ก่อนแก้" (ถ่าย 2026-12-14 21:39–21:40)

- โค้ด: tag `C27` = `bcc2915` (green-area-c17 · checkout บน `gis-unlock` ในเครื่องที่ย้ายชั่วคราว ดู `logs/c32-gis-unlock.log`)
- เว็บ: `c27_demo.py` (ตัวครอบนอก repo แบบเดียวกับ C27 · เพดาน ledger 57) ต่อกับ T0 ในเครื่อง `<T0 runtime>` = gis-t0-runtime-c25r2-20261208
- proof-only ก่อนรัน: ledger_top 57 · ledger_source_match true · ฐาน `postgres` และ `gis_t1_upgrade` (`logs/c32-t0-proof.log`)
- บัญชี: บัญชีทดสอบ officer ที่เดโมสร้างใหม่บน T0 (`@example.invalid`) · ผู้ใช้พิมพ์รหัสผ่านและล็อกอินเอง
- browser: viewport 760x900 · ภาพหน้าจอจริง แปลง JPG → PNG โดยเปลี่ยนแค่ฟอร์แมต · ไม่แต่งภาพ
- ตรวจข้อความในหน้าก่อนถ่าย: ไม่พบอีเมลหรือรูปแบบ key (regex บน innerText)

## ข้อมูลสังเคราะห์ที่ใช้ (ไม่ใช่ LDD จริง · ชุดเดิมจาก C27 ที่อยู่ใน T0 แล้ว ไม่ได้อัปโหลดใหม่)
Dataset "C27 ชุดสังเคราะห์ กรุงเทพฯ" · Bangkok Metropolis ปี 2023 · การใช้ที่ดิน LDD · Dataset ID 538fdc37-5d29-4293-8092-0d0bbcc5898c · source label "C27 synthetic (not real LDD)" · สร้างด้วย `gis-w6-work/c27/make_synthetic.py`

| ภาพ | สถานะ | ข้อมูลสังเคราะห์ / วิธีไปถึง |
|---|---|---|
| `c32-before-1-home.png` | หน้าแรกของ "จัดการข้อมูล GIS" แท็บ "ชุดข้อมูล" ก่อนเลือกชุด | หลังล็อกอิน officer · ยังไม่เลือก dataset |
| `c32-before-2-upload-form.png` | dialog "อัปโหลด LDD ZIP เป็นฉบับใหม่" ค่าเริ่มต้น (อัปโหลดเดี่ยว · ยังไม่เลือกไฟล์ · EPSG:32647 · encoding อ่านจาก .cpg) | เลือก dataset C27 → กด "อัปโหลด LDD ZIP" · กด "ยกเลิก" หลังถ่าย ไม่ได้ส่ง |
| `c32-before-3-failed-report.png` | รายงานการตรวจ "ไม่ผ่าน (Rejected)" รหัส "ขาดไฟล์ .prj" | ฉบับที่ 3 = part-c-broken.zip (1078 bytes · SHA256 cf9ad42c…476a9d09 · ไม่มี .prj) → "งานและรายงานฉบับนี้" → "ดูงานตรวจสอบ 1" |
| `c32-before-4-activate.png` | ฉบับที่ 1 "ตรวจผ่านแล้ว" กับแผงเปิดใช้ (ปุ่ม "เปิดใช้ LDD (Local)", "ย้อนกลับมาฉบับนี้", "ถอนฉบับนี้") | ฉบับที่ 1 = part-a.zip (2235 bytes · SHA256 210696d8…99981c69) · ไม่ได้กดปุ่มใด |

ภาพหลังแก้ต้องใช้ dataset เดียวกันและไปถึงด้วยขั้นตอนเดียวกัน
