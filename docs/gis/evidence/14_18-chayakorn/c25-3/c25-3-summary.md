# C25-3: ข้อความเมื่อชุดเปลี่ยนระหว่างเตรียมข้อมูล (GIS_SET_CHANGED_DURING_PREPARE)

สถานะ: **ส่งแล้ว 16 ธ.ค. 2569** · fix `8312946` และชื่อเทสต์ `0534d3f` push แล้วบน `07_11-chayakorn-c25` (green-area-c17) พร้อม tag `C25-3` → `0534d3f`

| tag (annotated) | tag object | commit | เนื้อหา |
|---|---|---|---|
| `C25-3` | `5a02b90` | `0534d3f` | fix `8312946` + ชื่อเทสต์ภาษาไทยที่ใช้ถ่ายภาพ |
| `C27-2` | `af86133` | `55bef5b` | fix `e42a284` + เทสต์กันถอยหลังของแผงสถานะชุด |
| `C32` | `6428eaf` | `a33612f` | คำไทย 4 ขั้น และรหัสดิบในกล่องรายละเอียดทางเทคนิค · ภาพหลังแก้ทั้ง 4 ถ่ายจาก commit นี้ |

- push 2026-12-16 ด้วย `git push origin 07_11-chayakorn-c25 --tags` (ผู้ใช้อนุมัติในแชต) · `bcc2915..a33612f` · ไม่ force
- ก่อน push ตรวจแล้ว: tag ในเครื่อง 49 ตัวตรงกับ remote ทุกตัว (ชื่อและ object) · จึงมีแค่ 3 tag ใหม่นี้ที่ถูก push
- `ls-remote` หลัง push: `07_11-chayakorn-c25` = `a33612f` · `gis-unlock` = `44b7f82` (ไม่ได้แตะ) · `main` = `e158fce` (ไม่ได้แตะ)
- หลักฐานนี้ commit บน `14_18-chayakorn` (green-area-w5) แยก commit ต่องาน · hash ของ commit หลักฐานดูจาก `git log` ของบรานช์นั้น (เขียน hash ของ commit ลงในไฟล์ที่อยู่ใน commit เดียวกันไม่ได้)

### ภาพ `screens/c25-3-test-message.png`
- 1115x401 · 51,919 B · SHA256 `1acc3077cae0f9cb5d5c5a5030800d184ae94da2012a95662e8dc307e60caa0b` (`screens/sha256.txt`)
- ภาพหน้าจอ terminal ตอนรัน `npx vitest run src/components/GisJobSetChanged.test.js --reporter=verbose` · ผ่าน 2/2 · เห็นชื่อเทสต์ข้อ 1 ที่มีข้อความไทยใหม่
- **ในภาพมีพาธของเครื่อง** (prompt ของ PowerShell และบรรทัด `RUN` แสดงพาธเต็มของ `<home>\green-area-c17\green-area-frontend` ซึ่งมีชื่อผู้ใช้เครื่องอยู่ด้วย) · ใบงานห้ามแต่งภาพ จึงไม่ได้ลบหรือเบลอ และบันทึกไว้ที่นี่แทน · ในภาพไม่มีอีเมลหรือ key

## ผลงาน
- ข้อความเดียวทุกที่: "มีส่วนของชุดถูกเพิ่ม แก้ หรือถอนระหว่างที่ระบบเตรียมข้อมูล กรุณากดขอลองใหม่"
  - ประกาศครั้งเดียวเป็น `SET_CHANGED_DURING_PREPARE_MESSAGE` ใน `utils/gisClient.js`
  - ใช้ใน 3 ที่: ข้อความ error ของ API (ตาราง `messages` ใน gisClient.js · เอาคำอังกฤษ "(prepare)" ออก), ตาราง `errors` ของรายงาน LDD (`NativeReport` ใน GisManagement.js) และบรรทัดสถานะของงาน (`JobDetail`)
- บรรทัดสถานะของงาน: ถ้างานมี `error_code` = `transient` และรอบล่าสุด (`attempt_no` = `job.attempt_count`) มี `validation_report.error_code` = `GIS_SET_CHANGED_DURING_PREPARE` จะแสดงข้อความนี้แทน "ปัญหาชั่วคราวของระบบ"
  - ใช้ข้อมูลรอบจาก `/jobs/{id}/attempts` ที่หน้ารายละเอียดงานอ่านอยู่แล้วสำหรับงานที่ผู้ใช้เลือก จึงไม่มีคำขอเพิ่ม และไม่อ่านรอบของงานอื่นในรายการ (เทสต์ตรวจว่าเรียก attempts เฉพาะงานที่เปิด)
  - ถ้ารหัสนี้อยู่แค่รอบเก่า ไม่ใช่รอบล่าสุด บรรทัดสถานะยังเป็น "ปัญหาชั่วคราวของระบบ" ตามเดิม
- ไม่ได้แก้: ตาราง messages ของ GeoTIFF, migration 057, backend ทั้งหมด

| commit | ไฟล์ |
|---|---|
| `8312946` fix(gis): say that the set changed when a prepare job failed for that reason | `GisManagement.js` (+6/−2 บรรทัด), `utils/gisClient.js`, `utils/gisClient.test.js` (ข้อความที่คาดเปลี่ยนเป็นข้อความใหม่), เทสต์ใหม่ `GisJobSetChanged.test.js` |

## API ส่งรายงานของรอบมาจริงหรือไม่ (ตรวจก่อนแก้หน้าเว็บ)
ตรวจจากโค้ด ไม่ได้เรียก API จริง:
- 057 (`gis.ldd_prepare_worker`, action `heartbeat`/`complete`/`fail`) เมื่อ fingerprint ของชุดเปลี่ยน: ตั้ง attempt เป็น `failed` + `error_code='invalid_data'` + `validation_report` ที่มี `error_code: GIS_SET_CHANGED_DURING_PREPARE`, ตั้ง job เป็น `failed` + `error_code='transient'`
- `gis_read('attempts')` → `api_read_row` → `phase1_api_read_row` (034) ส่งคอลัมน์ `validation_report` ทั้งก้อน · wrapper รุ่นหลัง (035, 036, 048, 049) ไม่แตะ `attempts`
- `GisService.read` กรองแค่ key ใน `_HIDDEN_KEYS` (token, worker_id ฯลฯ) ไม่กรอง `validation_report`
- เทสต์ฐานข้อมูล `dev/gis_local/upload_057_lifecycle.sql` ตรวจว่า attempt มี `validation_report->>'error_code'` = รหัสนี้
- สรุป: API ส่งรายงานของรอบมา จึงแก้ที่หน้าเว็บอย่างเดียว ไม่แตะ backend

## การแปลงเป็น 409 ใน gis_service.py
- คงไว้ตามใบงาน (`_CONFLICTS` มี `GIS_SET_CHANGED_DURING_PREPARE`)
- **ตอนนี้ไม่มีทางไหนเรียกถึง**: ค้นทั้ง repo แล้ว ไม่มี `RAISE EXCEPTION 'GIS_SET_CHANGED_DURING_PREPARE'` · 057 คืนรหัสนี้เป็นค่าใน JSON ให้ worker และเก็บไว้ในรายงานของรอบ ไม่ได้ส่งเป็น error ของ RPC จึงไม่ผ่าน `map_rpc_error`

## ผลเทสต์
| รอบ | cwd | HEAD | คำสั่ง | ผล | log |
|---|---|---|---|---|---|
| ก่อนแก้ | `<gis-w7-work>\wt-bcc2915\green-area-frontend` (worktree ที่ tag C27) | `bcc2915` | `npx vitest run src/components/GisJobSetChanged.test.js` | **ล้ม 2/2** (หาข้อความใหม่ไม่เจอ) | `logs/c25-3-vitest-bcc2915.log` |
| หลังแก้ | `<green-area-c17>\green-area-frontend` | `e42a284` | คำสั่งเดียวกัน | **ผ่าน 2/2** | `logs/c25-3-vitest-new.log` |
| frontend ทั้งชุด | `<green-area-c17>\green-area-frontend` | `e42a284` | `npx vitest run` | ผ่าน 486/486 (58 ไฟล์ · เดิม 483 + ใหม่ 3) | `<gis-w7-work>\c32\logs\c32-vitest-after-c25-3-c27-2.log` |
| backend ทั้งชุด | `<green-area-c17>\green-area-backend` | `e42a284` | `$py -m pytest -q -rs -p no:cacheprovider` | ผ่าน 2,322 · ข้าม 81 · ล้ม 2 (CRLF 2 ข้อเดิม · backend ไม่เปลี่ยนในงานนี้) | `<gis-w7-work>\c32\logs\c32-backend-after-c25-3-c27-2.log` |

- เทสต์ใหม่อยู่ในไฟล์แยก `GisJobSetChanged.test.js` จึงรันบน bcc2915 ได้โดยไม่ปนเทสต์ของหัวหน้าที่ cherry-pick มา (คัดลอกไฟล์เทสต์จาก commit `8312946` เข้า worktree ตอนรัน ไม่ได้ commit ที่นั่น)
- worktree ใช้ `node_modules` ของ green-area-c17 ผ่าน junction (package.json และ package-lock.json ไม่ต่างระหว่าง bcc2915 กับ HEAD)
- ข้อมูลในเทสต์ใช้รูปแบบเดียวกับที่ API คืน: job `kind: prepare_ldd_edition`, `state: failed`, `error_code: transient`; attempt `error_code: invalid_data` และ `validation_report` ตามคีย์ของ `fail_report` ใน 057
- เทสต์ข้อ 1: รอบล่าสุดมีรหัสนี้ → บรรทัดสถานะ (นอก `<article>` ของประวัติรอบ) ขึ้นข้อความใหม่, ไม่มี "ปัญหาชั่วคราวของระบบ", รายงานขึ้น "รหัสผลตรวจ: <ข้อความ>", ปุ่ม "ขอลองใหม่" ยังอยู่ และเรียก attempts เฉพาะงานที่เปิด
- เทสต์ข้อ 2: รหัสอยู่แค่รอบเก่า → บรรทัดสถานะยังเป็น "ปัญหาชั่วคราวของระบบ"

## ข้อจำกัด
- รอบล่าสุดหาได้จากหน้าแรกของ `/jobs/{id}/attempts` เท่านั้น (เรียงตามเวลาเริ่ม หน้าละ 20 ตามค่าเริ่มต้นของ API) ถ้างานมีรอบเกินหน้าแรก บรรทัดสถานะจะกลับไปใช้ "ปัญหาชั่วคราวของระบบ" ซึ่งเป็นทางที่ปลอดภัย (ไม่แสดงเหตุผลที่ไม่มีหลักฐาน)
- การตรวจว่า API ส่งรายงานมาจริงเป็นการอ่านโค้ด SQL/Python และอ้างเทสต์ lifecycle ของ 057 ไม่ได้เรียก API บน T0 ด้วยงานที่ล้มด้วยรหัสนี้จริง
- ส่วนเตรียมข้อมูลใน `LddPreparedPreview.js` ยังไม่ได้แสดงข้อความนี้ (ใบงานระบุเฉพาะบรรทัดสถานะของงานและตารางรายงาน)

## ยังไม่ได้ตรวจ
- ยังไม่ได้เห็นข้อความบนเว็บจริง เพราะยังสร้างสถานการณ์ "ชุดเปลี่ยนระหว่างเตรียมข้อมูล" บน T0 ไม่ได้ (worker เตรียมข้อมูลเสร็จในไม่กี่วินาที ต้องเพิ่ม/ถอนส่วนให้ทันระหว่างนั้น) · ข้อเสนอเรื่องภาพอยู่ในรายงานส่วน C
- ยังไม่ได้รันเทสต์ฐานข้อมูล T1/T2 ใหม่ (ไม่ได้แก้ backend หรือ migration)

## ภาพของ C25-3 (ผู้ใช้ถ่ายเอง)
- สร้างสถานการณ์บนเว็บไม่ได้ (worker เตรียมข้อมูลเสร็จในไม่กี่วินาที) จึงใช้ภาพหน้าจอผลเทสต์แบบ verbose ตามที่ใบงานอนุญาต
- commit `0534d3f` ใส่ข้อความไทยในชื่อเทสต์ข้อ 1 ของ `GisJobSetChanged.test.js` เท่านั้น สิ่งที่เทสต์ตรวจไม่เปลี่ยน
- ผู้ใช้รันคำสั่ง PowerShell และถ่ายหน้าจอเอง ไม่ได้สร้างภาพจาก log ด้วยสคริปต์
