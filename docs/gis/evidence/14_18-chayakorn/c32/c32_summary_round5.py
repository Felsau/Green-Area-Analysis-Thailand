import sys
sys.path.insert(0, r'<gis-w7-work>\c32')
from edit_helper import edit

P = r'<gis-w7-work>\c32\c32-summary.md'
ROUND5 = """- เส้นตายพุธ 16 ธ.ค.: ข้อ 3 ผ่านก่อนเส้นตาย จึงไม่ได้ revert

## รอบ 5 (15–16 ธ.ค. 2569): คำว่า Local ที่ผู้ใช้เห็น และภาพหลังแก้

### ส่วน A: commit `97708f2` บน `07_11-chayakorn-c25` (ในเครื่อง · ยังไม่ push · ยังไม่ติด tag)
`fix(gis): say test-on-this-machine-only instead of Local on the GIS page` · 7 ไฟล์ +19/−16

| ที่ | คำเดิม | คำใหม่ |
|---|---|---|
| LddPublicationActions.js ปุ่ม | เปิดใช้ LDD (Local) | เปิดใช้ LDD (ใช้ทดสอบในเครื่องเท่านั้น) |
| LddPublicationActions.js aria-label ของแผง | เปิดใช้ LDD ใน Local Dashboard | แผงเปิดใช้ LDD ใช้ทดสอบในเครื่องเท่านั้น |
| GeoTiffPublicationActions.js ปุ่ม | เปิดใช้ GeoTIFF (Local) | เปิดใช้ GeoTIFF (ใช้ทดสอบในเครื่องเท่านั้น) |
| GeoTiffPublicationActions.js aria-label ของแผง | เปิดใช้ GeoTIFF ใน Local Dashboard | แผงเปิดใช้ GeoTIFF ใช้ทดสอบในเครื่องเท่านั้น |
| GisManagement.js หัวหน้า | GREENLENS / LOCAL SANDBOX | GREENLENS / ใช้ทดสอบในเครื่องเท่านั้น |
| GisManagement.js แถบ | Local Sandbox | ใช้ทดสอบในเครื่องเท่านั้น |
| GisManagement.js หน้าต่างยืนยัน | ดำเนินการกับข้อมูลใน Local Sandbox เท่านั้น ระบบหลังบ้านจะตรวจสิทธิ์และสถานะล่าสุดอีกครั้ง | คำสั่งนี้ใช้ทดสอบในเครื่องเท่านั้น ระบบหลังบ้านจะตรวจสิทธิ์และสถานะล่าสุดอีกครั้ง |
| GisManagement.js ข้อความช่วยเหลือ | การเปิดใช้ / ถอน / ย้อนกลับฉบับยังปิดอยู่ใน Local Sandbox … | การเปิดใช้ / ถอน / ย้อนกลับฉบับยังปิดอยู่ หน้านี้ใช้ทดสอบในเครื่องเท่านั้น … |
| GisManagement.js ขอบเขตการใช้งาน | ไฟล์ที่อัปโหลดใช้เฉพาะ Local Sandbox … | ไฟล์ที่อัปโหลดใช้เฉพาะการทดสอบในเครื่อง … |
| GisManagement.js ข้อความเตือนเมื่อปิดระบบ | …การตั้งค่าไม่ใช่ Local Target ที่อนุญาต | …การตั้งค่าไม่ใช่เครื่องทดสอบที่อนุญาต |

- ไม่ได้เปลี่ยน: ข้อความที่ส่งเป็น `reason` ใน body (`เปิดใช้ LDD ใน Local Dashboard`, `เปิดใช้ GeoTIFF Local โดยยอมรับ…`) · AppHeader.js · MapLegend.js · placeholder ของเครื่องมือนักพัฒนา (แสดงเฉพาะเมื่อตั้ง `VITE_GIS_DEV_TOOLS`)
- เทสต์เดิมที่เปลี่ยนชื่อที่ค้นหา (ความเข้มเท่าเดิม): GisWording.test.js (ชื่อแผง 1 · ชื่อปุ่ม LDD 2) · GeoTiffPublicationActions.test.js (ปุ่ม 1) · PublishedLddSummary.test.js (getByText 1) · LddPublicationActions.test.js (ปุ่ม 2 · เทสต์ reason บรรทัด 47 คงเดิม)
- เทสต์ (ค) ที่เพิ่มใน `expectPlainThai` (GisWording.test.js): นอกกล่อง "รายละเอียดทางเทคนิค" ต้องไม่มี `/\\(Local\\)/i` และ `/Local\\s+Sandbox/i`

| รอบ | cwd | HEAD | คำสั่ง | ผล | log |
|---|---|---|---|---|---|
| (ค) ก่อนแก้ | `<gis-w7-work>\\wt-c752cfb\\green-area-frontend` (คัดลอกเทสต์ใหม่เข้าไป) | `a87c28d` | `npx vitest run src/components/GisWording.test.js` | **ล้ม 5/7** (`home: "Local Sandbox" is visible` จากหัวหน้า, รายการประมวลผล, หาแผง GeoTIFF/ปุ่ม LDD ชื่อใหม่ไม่เจอ 3) | `logs/c32-local-tests-old.log` |
| (ค) หลังแก้ | `<green-area-c17>\\green-area-frontend` | `97708f2` | คำสั่งเดียวกัน | ผ่าน 7/7 | `logs/c32-local-tests-new.log` |
| frontend ทั้งหมด | `<green-area-c17>\\green-area-frontend` | `97708f2` | `npx vitest run` | ผ่าน 499/499 (61 ไฟล์) | `logs/c32-vitest-local.log` |
| backend ทั้งหมด | `<green-area-c17>\\green-area-backend` | `97708f2` | `$py -m pytest -q -rs -p no:cacheprovider` | ผ่าน 2,322 · ข้าม 81 · ล้ม 2 = ข้อ CRLF เดิม · รอบนี้ไม่ได้แก้ backend | `logs/c32-backend-local.log` |

### ส่วน B: ภาพหลังแก้ที่ `97708f2` บน T0 ในเครื่อง
- รายละเอียด การเทียบก่อน/หลัง และเลย์เอาต์ที่ดูผิดปกติ 7 ข้อ: `c32-after-notes.md`
- `screens/c32-after-1-home.png` `fb97fde3…cf9b5131a` · `c32-after-2-upload-form.png` `e43a4265…aec8340b2a` · `c32-after-3-failed-report.png` `c5971c26…cb4267844` · `c32-after-4-activate.png` `c9c0c959…f8cb570b2d` (เต็มใน `screens/sha256.txt`)
- ต้องต่ออายุ token ของ gateway ใน T0 ก่อน (หมดอายุ 15 ธ.ค. 21:16) · ผู้ใช้อนุมัติในแชต 16 ธ.ค. · ไม่แตะฐานข้อมูล (`logs/c32-t0-key-renew.log`)
- ลองอาการ C27-2 ข้อ 2 แบบหน่วงเน็ตระหว่างเปิด T0 (00:37–00:42 · ไม่ถึง 20 นาที) · ผลอยู่ใน `<gis-w7-work>\\c27-2\\c27-2-summary.md`
- รายงานตอนปิดเดโม: ledger/profiles เดิม/ตาราง public เดิมไม่เปลี่ยนทั้งสองฐาน · source ไม่เปลี่ยน · `owned_workers_removed: true` · `cleanup_errors: []` · `docker ps -a` ไม่มี worker ใหม่ค้าง
- `gis-unlock` ในเครื่องย้ายไป `97708f2` ชั่วคราว แล้วคืนเป็น `44b7f82` (2026-12-16 00:46) · rev-parse = ls-remote = `44b7f82` · commit ที่ยังไม่ push บน `07_11-chayakorn-c25`: 14 (`logs/c32-gis-unlock.log`)
- ข้อมูลที่เพิ่มบน T0 รอบนี้ (ฐาน postgres): บัญชีทดสอบชุดใหม่ของเดโม · ชุดข้อมูลสังเคราะห์ 2 ชุด (กรุงเทพฯ 2021, 2020) · ฉบับร่าง 2 ฉบับ (ส่วน w1 ของแต่ละชุด · ยังไม่ส่งตรวจ)
"""

edit(P, [
    ("- เส้นตายพุธ 16 ธ.ค.: ข้อ 3 ผ่านก่อนเส้นตาย จึงไม่ได้ revert\n", ROUND5),
    ("14. **คงข้อความ GeoTIFF ว่า",
     "15. **ต่ออายุ token ของ gateway ใน T0 (รอบ 5)** ใบงานไม่ได้เขียน · หยุดถามผู้ใช้ก่อน แล้วทำหลังได้อนุมัติ · ใช้ secret เดิม รูปแบบและอายุเท่า `manage.py prepare` · แก้แค่ 2 บรรทัด key ใน `kong.yml` · รีสตาร์ตแค่ gateway · ไม่สำรอง `kong.yml` เดิมเพราะ token เดิมหมดอายุแล้วและห้ามคัดลอกโฟลเดอร์ runtime\n"
     "16. **ลอง C27-2 ด้วยการหน่วงที่ `Response.prototype.json` ในหน้าเว็บ** browser pane ไม่มีตัวหน่วงเน็ตแบบ DevTools และ `gisClient.js` เก็บ `fetch` ไว้ตั้งแต่โหลดโมดูล การครอบ `window.fetch` จึงไม่มีผล · หน่วงเฉพาะ response จาก `127.0.0.1:55422` แล้วคืนค่าเดิมหลังลอง · ไม่ได้แก้โค้ดใน repo\n"
     "17. **สร้างชุดสังเคราะห์ใหม่ 2 ชุดบน T0 เพื่อลอง C27-2** อาการเกิดตอนอัปโหลดส่วนแรกของชุดว่าง จึงต้องใช้ชุดที่ยังไม่มีส่วน · ใช้ปี 2021 และ 2020 (2022/2023 มีชุดอยู่แล้ว) · ไม่ส่งตรวจต่อ\n"
     "14. **คงข้อความ GeoTIFF ว่า"),
    ("- ข้อ 3 ยังไม่ได้ดูบนเว็บจริงว่าเลย์เอาต์ 4 ขั้นอ่านง่ายบนจอแคบ (CSS เปลี่ยนแค่ป้ายเลขขั้น)\n",
     "- ข้อ 3: ดูบนเว็บจริงแล้วที่ 760 px เท่านั้น (ภาพหลังแก้ · ข้อสังเกตใน `c32-after-notes.md`) · ยังไม่ได้ดูบนจอมือถือ\n"
     "- เลย์เอาต์ที่ดูผิดปกติ 7 ข้อใน `c32-after-notes.md` ยังไม่ได้แก้ (ใบงานรอบ 5 สั่งให้จดไว้ก่อน)\n"
     "- token ใหม่ของ T0 หมดอายุ 2026-12-23 00:30 · ถ้าใช้ T0 หลังวันนั้นต้องต่ออายุอีก\n"),
    ("- `screens/c32-before-1..4.png` · `screens/c32-step1-1..4.png` ·",
     "- `c32-after-notes.md` · `screens/c32-after-1..4.png` · `renew_t0_keys.py` · `diag_ready.py` · `diag_exp.py` · `save_shot.py` · `logs/c32-t0-key-renew.log` · `logs/c32-t0-proof-after.log` · `logs/c32-local-tests-old.log` · `logs/c32-local-tests-new.log` · `logs/c32-vitest-local.log` · `logs/c32-backend-local.log`\n"
     "- `screens/c32-before-1..4.png` · `screens/c32-step1-1..4.png` ·"),
])
print('ok')
