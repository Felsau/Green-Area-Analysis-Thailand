# C32 ข้อ 1 · cherry-pick บน 07_11-chayakorn-c25 (ไว้ใช้ใน c32-summary.md)

- ฐาน: `bcc2915` (tag C27) · `git fetch origin` แล้ว (ไม่ได้ pull) · cherry-pick ทีละตัว ไม่ได้ merge บรานช์ gis-ui-fixes
- core.autocrlf=true (ไม่ได้แก้) · ไม่ใช้ --renormalize · ไฟล์ที่เปลี่ยนใน index เป็น LF ทั้ง 8 ไฟล์ (`git ls-files --eol` = i/lf)
- commit คงผู้เขียนและข้อความเดิมของหัวหน้า (felsau) · ไม่ได้ใส่ -x

| ต้นทาง | commit ใหม่ | conflict |
|---|---|---|
| d372198 fix(gis): describe the LDD fields the upload actually accepts | `ac14a78` | GisManagement.js |
| 8572b4c feat(gis): read an LDD package's CRS and Thai encoding instead of asking | `b35cb13` | routers/gis.py, GisManagement.js, GisManagement.test.js + 2 เทสต์ที่ชนเชิงความหมาย |
| 2840456 test(gis): compute future token times when the test runs | `a28e3bd` | ไม่มี |

ไฟล์ที่เปลี่ยนรวม (bcc2915..a28e3bd): gis_ldd_declare.py (ใหม่), gis_ldd_storage.py, gis_schemas.py, routers/gis.py, tests/test_gis_ldd_declare.py (ใหม่), tests/test_gis_runtime_unit.py, GisManagement.js, GisManagement.test.js · ตรงกับไฟล์ของ 3 commit ต้นทาง ไม่มีไฟล์อื่น

## conflict แต่ละจุด

1. **d372198 · `GisManagement.js` · FormDialog ส่วน `form.type === 'upload'`**
   - ชน: C27 ย้ายฟิลด์อัปโหลดทั้งหมดไปไว้ในคอมโพเนนต์ `LddUploadFields` (เพิ่มตัวเลือกอัปโหลดเดี่ยว/ชุด และ set_part) ส่วนหัวหน้าแก้ข้อความในฟิลด์เดิมที่อยู่ใน FormDialog
   - แก้: คง `<LddUploadFields dataset={dataset} />` (โครง C27) แล้วนำ 2 จุดของหัวหน้าไปใส่ใน `LddUploadFields`: ข้อความตัวเลือก encoding `auto` ใหม่ และย่อหน้าช่วยเหลือใหม่ (LU_CODE, LUL1_CODE หรือ LU_ID_L1, Shape_Area หรือ AREA_SQM) · diff ที่ได้ตรงกับ diff ของหัวหน้าทุกตัวอักษร ต่างแค่ตำแหน่ง
2. **8572b4c · `routers/gis.py` · ท้าย `upload_ldd`**
   - ชน: C27 เปลี่ยนการส่งเป็น dict `payload` แล้วใส่ `set_part` เมื่อมี ส่วนหัวหน้าเพิ่ม `_ldd_declarations(...)` และส่ง crs/encoding ที่อ่านจากไฟล์
   - แก้ (เก็บทั้งสองฝั่ง): เรียก `_ldd_declarations` ก่อนสร้าง `payload` · ใส่ `crs`/`encoding` ที่ได้ลงใน `payload` · คง `set_part` ของ C27 · คงฟังก์ชัน `_ldd_declarations` ของหัวหน้าทั้งฟังก์ชัน
3. **8572b4c · `GisManagement.js` · FormDialog ส่วน `form.type === 'upload'` (จุดเดียวกับข้อ 1)**
   - ชน: หัวหน้าย้าย select CRS/Encoding เข้า `<details>` "กำหนด CRS และ Encoding เอง" (CRS ค่าเริ่มต้น `auto`) และเปลี่ยนข้อความช่วยเหลือ
   - แก้: คง `<LddUploadFields>` และแทนที่ select CRS/Encoding + ย่อหน้าช่วยเหลือภายในคอมโพเนนต์ด้วยบล็อก `<details>` และย่อหน้าใหม่ของหัวหน้า (ปรับแค่การย่อหน้า) · ตัวเลือก set_part ของ C27 อยู่ครบ
4. **8572b4c · `GisManagement.test.js` · เทสต์ "LDD upload requires backend local-storage capability…"**
   - ชน: C27 เปลี่ยนเป็น `await screen.findByLabelText(...)` ส่วนหัวหน้าเปลี่ยนค่าที่คาดของ CRS เป็น `'auto'`
   - แก้ (เก็บทั้งสองฝั่ง): ใช้ `await findByLabelText` ของ C27 กับค่าที่คาด `'auto'` ของหัวหน้า · คง helper `submitLdd` และเทสต์ใหม่ 2 ข้อของหัวหน้า
5. **8572b4c · `GisManagement.test.js` · ชนเชิงความหมาย (git ไม่แจ้ง conflict)**
   - อาการ: เทสต์ของ C27 2 ข้อ ("single LDD upload sends query without set_part" และ "set LDD upload sends set_part and blocks submit with invalid name") ล้ม เพราะคาด `crs: 'EPSG:32647'` ซึ่งเป็นค่าเริ่มต้นเดิม แต่หลัง 8572b4c ค่าเริ่มต้นเป็น `'auto'`
   - แก้: เปลี่ยนค่าที่คาดใน 2 ข้อนี้เป็น `crs: 'auto'` ตามค่าเริ่มต้นใหม่ · ยังตรวจ query ทั้งก้อนแบบ `toEqual` เหมือนเดิม (ไม่ได้ผ่อนเทสต์) · ไม่ได้แตะเทสต์ GeoTIFF ที่ใช้ `EPSG:32647`
   - ผล: GisManagement.test.js 56/56 · tests/test_gis_ldd_declare.py 28 passed (รันก่อน `--continue`)

## หลังรันเทสต์เต็มชุด (HEAD a28e3bd) · ยังแก้ไม่ได้ภายในกติกา หยุดรอผู้ใช้
6. **ชนเชิงความหมาย ระหว่าง 8572b4c กับเทสต์ backend ของเรา (C25) `tests/test_ldd_upload_api.py::test_upload_ldd_passes_set_part_only_when_given`**
   - อาการ: `FileNotFoundError` ที่ `routers/gis.py:253` `_ldd_declarations` → `store.open_object(sha256)`
   - สาเหตุ: เทสต์ของเราแทน `store.receive` ด้วย fake ที่คืน sha256 `'a'*64` โดยไม่เขียนไฟล์ลง storage · หลัง 8572b4c ถ้า encoding เป็น `auto` (ค่าเริ่มต้น) API จะเปิดไฟล์ที่เก็บไว้เพื่ออ่าน .prj/.cpg จึงหาไฟล์ไม่เจอ
   - ไม่ใช่ CRLF หรือเวลา · ในการใช้งานจริงไฟล์ถูกเขียนลง storage ก่อนเสมอ ปัญหาอยู่ที่ fake ของเทสต์
   - ไฟล์ที่ต้องแก้ (`tests/test_ldd_upload_api.py`) ไม่อยู่ใน 3 ไฟล์ที่ใบงานให้กติกาแก้ conflict ไว้ จึงยังไม่แก้
   - **แก้แล้ว (ผู้ใช้อนุมัติ "แบบส่งค่าระบุ" 2026-12-14):** commit `579558c` (ผู้เขียน Chayakorn05) ส่ง `crs=EPSG:32647&encoding=cp874` ในคำขอทั้ง 2 ครั้งของเทสต์นี้ · ยังตรวจ set_part ครบเหมือนเดิม · เส้นทาง `auto` มีเทสต์ของหัวหน้าใน `tests/test_gis_ldd_declare.py` · ไฟล์นี้อยู่นอก 3 ไฟล์ของใบงาน แก้เพราะผู้ใช้อนุมัติในแชต
   - ผล: test_ldd_upload_api.py 69 passed · backend เต็มชุด 2321 passed, 81 skipped, 2 failed (CRLF 2 ข้อเดิม) (`logs/c32-backend-after-testfix.log`) · 2 ข้อ CRLF รันแยกบนสำเนา LF ผ่าน 2/2 (`logs/c32-backend-crlf-rerun.log` · ไฟล์ทั้งสองและเทสต์ไม่เปลี่ยนระหว่าง a28e3bd กับ 579558c)
