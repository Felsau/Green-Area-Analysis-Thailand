# C32 · สรุปงาน: นำการแก้ฟอร์มอัปโหลด LDD ของหัวหน้า (gis-ui-fixes) เข้ามาต่อจาก C27

สถานะ: **ส่งแล้ว 16 ธ.ค. 2569** · โค้ด push แล้วพร้อม tag `C32` → `a33612f` (ผู้ใช้ตรวจ `a33612f` และภาพหลังแก้ทั้ง 4 แล้วว่าผ่าน) · หลักฐาน commit และ push บน `14_18-chayakorn` · ข้อ 1 ทำ 14 ธ.ค. · ข้อ 3–8 ทำ 15–16 ธ.ค. (รอบ 4–6)

| tag (annotated) | tag object | commit | เนื้อหา |
|---|---|---|---|
| `C25-3` | `5a02b90` | `0534d3f` | fix `8312946` + ชื่อเทสต์ภาษาไทยที่ใช้ถ่ายภาพ |
| `C27-2` | `af86133` | `55bef5b` | fix `e42a284` + เทสต์กันถอยหลังของแผงสถานะชุด |
| `C32` | `6428eaf` | `a33612f` | คำไทย 4 ขั้น และรหัสดิบในกล่องรายละเอียดทางเทคนิค · ภาพหลังแก้ทั้ง 4 ถ่ายจาก commit นี้ |

- push 2026-12-16 ด้วย `git push origin 07_11-chayakorn-c25 --tags` (ผู้ใช้อนุมัติในแชต) · `bcc2915..a33612f` · ไม่ force
- ก่อน push ตรวจแล้ว: tag ในเครื่อง 49 ตัวตรงกับ remote ทุกตัว (ชื่อและ object) · จึงมีแค่ 3 tag ใหม่นี้ที่ถูก push
- `ls-remote` หลัง push: `07_11-chayakorn-c25` = `a33612f` · `gis-unlock` = `44b7f82` (ไม่ได้แตะ) · `main` = `e158fce` (ไม่ได้แตะ)
- หลักฐานนี้ commit บน `14_18-chayakorn` (green-area-w5) แยก commit ต่องาน · hash ของ commit หลักฐานดูจาก `git log` ของบรานช์นั้น (เขียน hash ของ commit ลงในไฟล์ที่อยู่ใน commit เดียวกันไม่ได้)
ข้อ 1 คือ cherry-pick ไม่ได้ใช้ทางสำรอง (ข้อ 2) · ข้อ 4–8 อยู่ในหัวข้อ "C32 ข้อ 4–8" · ส่วนประมวลผล/GeoTIFF และข้อ 3 อยู่ในหัวข้อ "รอบ 4 (15 ธ.ค. 2569)" · ภาพหลังแก้ทั้ง 4 ถ่ายจาก `a33612f` = tag C32 (หัวข้อ "รอบ 6" และ `c32-after-notes.md`)

## ผลงาน
- บน `07_11-chayakorn-c25` (green-area-c17) ต่อจาก tag C27 `bcc2915` · ตารางนี้เป็น commit ของข้อ 1 · commit ของข้อ 4–8 อยู่ในหัวข้อ "C32 ข้อ 4–8"

| commit ใหม่ | มาจาก | ผู้เขียน | เรื่อง |
|---|---|---|---|
| `ac14a78` | cherry-pick `d372198` | felsau | ข้อความช่วยเหลือบอกคอลัมน์ LDD ที่ระบบรับจริง (LU_CODE · LUL1_CODE หรือ LU_ID_L1 · Shape_Area หรือ AREA_SQM) |
| `b35cb13` | cherry-pick `8572b4c` | felsau | API อ่าน CRS จาก .prj และ encoding ภาษาไทยเองเมื่อส่ง `auto` · ฟอร์มตั้ง CRS เป็น `auto` และย้ายช่องเลือกเองไปไว้ในส่วนพับ |
| `a28e3bd` | cherry-pick `2840456` | felsau | เทสต์คำนวณเวลาหมดอายุ token ตอนรันเทสต์ (ไม่ผูกกับวันที่ตายตัว) |
| `579558c` | แก้เพิ่ม (ผู้ใช้อนุมัติในแชต) | Chayakorn05 | เทสต์ set_part ของเราส่ง CRS/encoding แบบระบุค่า (ดูข้อ 6 ของ conflict) |
| `ca06516` | เทสต์เพิ่ม (ผู้ใช้สั่งในแชต) | Chayakorn05 | เทสต์ backend ใหม่ 1 ข้อ ตรวจโค้ดที่รวมสองฝั่งใน `upload_ldd` (conflict ข้อ 2): ส่ง set_part + `crs=auto` ด้วย ZIP สังเคราะห์ที่มี .prj (UTM 48N) และ .cpg ผ่าน storage จริง แล้วตรวจว่า payload มี set_part, crs `EPSG:32648` ที่อ่านจาก .prj และ encoding `auto` (คงไว้เพราะมี .cpg) · ไม่ได้แก้เทสต์เดิม |

- ไฟล์ที่เปลี่ยนรวม 9 ไฟล์ (`bcc2915..ca06516`)
  - 8 ไฟล์ตรงกับไฟล์ของ 3 commit ต้นทาง: `gis_ldd_declare.py` (ใหม่), `gis_ldd_storage.py`, `gis_schemas.py`, `routers/gis.py`, `tests/test_gis_ldd_declare.py` (ใหม่), `tests/test_gis_runtime_unit.py`, `GisManagement.js`, `GisManagement.test.js`
  - อีก 1 ไฟล์คือ `tests/test_ldd_upload_api.py` ใน `579558c` และ `ca06516`
- ไม่มี migration หรือ worker เปลี่ยน · ไม่ได้ merge บรานช์ gis-ui-fixes ทั้งบรานช์ · `git fetch origin` อย่างเดียว ไม่ได้ pull
- ไม่ได้แก้ `core.autocrlf` และไม่ได้ใช้ `--renormalize` · ไฟล์ที่เปลี่ยนทั้งหมดใน index เป็น LF (`git ls-files --eol` = `i/lf`)
- commit ที่ cherry-pick คงผู้เขียน วันที่ และข้อความเดิมของหัวหน้า (ไม่ได้ใส่ `-x`)

## สถานะก่อนเริ่ม (ข้อ 0 · ตรวจ 14 ธ.ค. 2569 ราว 21:20–21:30)

| รายการ | ผล |
|---|---|
| green-area-c17 | บรานช์ `07_11-chayakorn-c25` · ไม่มีไฟล์ค้าง · HEAD `bcc2915` ตรงตามคาด |
| ls-remote `gis-ui-fixes` | `2840456` (= commit สุดท้ายที่ต้อง cherry-pick) |
| ls-remote `ldd-recommend` | `09eb6e3` |
| ls-remote `gis-unlock` | `44b7f82` ตรงตามคาด |
| ls-remote `main` | **`e158fce` ไม่ใช่ `2f96884` ตามที่คาด** · ไม่ได้แตะ main และงานนี้ไม่ได้ใช้ main |
| green-area-w5 | สร้าง `14_18-chayakorn` จาก `origin/07_11-chayakorn` (`53d460c`) ในเครื่อง · ไม่ push · ถอด upstream ออกกัน push ผิดบรานช์ |
| T0 | Docker Desktop ไม่ได้เปิดอยู่ → เปิดแล้ว container หลัก 4 ตัว healthy · proof-only: ledger 027–057 (31 ตัว) ตรงกับ source ทั้ง `postgres` และ `gis_t1_upgrade` (`logs/c32-t0-proof.log`) |
| โฟลเดอร์งาน | `gis-w7-work` ข้าง `gis-w6-work` |

## Conflict และวิธีแก้

| # | commit | ไฟล์ | จุดที่ชน | วิธีแก้ |
|---|---|---|---|---|
| 1 | d372198 | `GisManagement.js` | FormDialog ส่วน `form.type === 'upload'`: C27 ย้ายฟิลด์อัปโหลดทั้งหมดไปไว้ในคอมโพเนนต์ `LddUploadFields` แต่หัวหน้าแก้ข้อความในฟิลด์ที่ตำแหน่งเดิม | คง `<LddUploadFields dataset={dataset} />` (โครง C27) แล้วนำข้อความตัวเลือก encoding `auto` และย่อหน้าช่วยเหลือใหม่ของหัวหน้าไปใส่ใน `LddUploadFields` · diff ที่ได้ตรงกับของหัวหน้าทุกตัวอักษร ต่างแค่ตำแหน่ง |
| 2 | 8572b4c | `routers/gis.py` | ท้าย `upload_ldd`: C27 สร้าง dict `payload` แล้วใส่ `set_part` เมื่อมี แต่หัวหน้าเพิ่ม `_ldd_declarations(...)` และส่ง crs/encoding ที่อ่านได้ | เก็บทั้งสองฝั่ง: เรียก `_ldd_declarations` ก่อนสร้าง `payload` แล้วใส่ crs/encoding ที่ได้ลงใน `payload` · คง `set_part` ของ C27 · คงฟังก์ชัน `_ldd_declarations` ของหัวหน้าทั้งฟังก์ชัน |
| 3 | 8572b4c | `GisManagement.js` | จุดเดียวกับข้อ 1: หัวหน้าย้าย select CRS/Encoding เข้า `<details>` "กำหนด CRS และ Encoding เอง" (CRS ค่าเริ่มต้น `auto`) และเปลี่ยนข้อความช่วยเหลือ | คง `<LddUploadFields>` แล้วแทน select CRS/Encoding และย่อหน้าช่วยเหลือในคอมโพเนนต์ด้วยบล็อก `<details>` และย่อหน้าใหม่ของหัวหน้า (ปรับแค่ย่อหน้า) · ตัวเลือกอัปโหลดเดี่ยว/ชุด และช่อง set_part ของ C27 อยู่ครบ |
| 4 | 8572b4c | `GisManagement.test.js` | เทสต์ "LDD upload requires backend local-storage capability…": C27 เปลี่ยนเป็น `await screen.findByLabelText(...)` แต่หัวหน้าเปลี่ยนค่าที่คาดของ CRS เป็น `'auto'` | เก็บทั้งสองฝั่ง: ใช้ `findByLabelText` ของ C27 กับค่าที่คาด `'auto'` ของหัวหน้า · คง helper `submitLdd` และเทสต์ใหม่ 2 ข้อของหัวหน้า |
| 5 | 8572b4c | `GisManagement.test.js` | **ชนเชิงความหมาย (git ไม่แจ้ง)**: เทสต์ C27 2 ข้อ (single/set LDD upload) คาด `crs: 'EPSG:32647'` ซึ่งเป็นค่าเริ่มต้นเดิม | เปลี่ยนค่าที่คาดเป็น `crs: 'auto'` ตามค่าเริ่มต้นใหม่ · ยังเทียบ query ทั้งก้อนด้วย `toEqual` เหมือนเดิม (ไม่ผ่อนเทสต์) · ไม่ได้แตะเทสต์ GeoTIFF ที่ใช้ `EPSG:32647` |
| 6 | 8572b4c | `tests/test_ldd_upload_api.py` | **ชนเชิงความหมาย พบตอนรัน backend เต็มชุด**: เทสต์ C25 `test_upload_ldd_passes_set_part_only_when_given` แทน `store.receive` ด้วย fake ที่คืน sha256 โดยไม่เขียนไฟล์ แต่หลัง 8572b4c ถ้า encoding เป็น `auto` (ค่าเริ่มต้น) API จะเปิดไฟล์ที่เก็บไว้ จึงเกิด `FileNotFoundError` | ไฟล์นี้อยู่นอก 3 ไฟล์ที่ใบงานให้กติกาไว้ จึงหยุดถามผู้ใช้ก่อน · ผู้ใช้เลือก "แบบส่งค่าระบุ" → commit `579558c` ส่ง `crs=EPSG:32647&encoding=cp874` ในคำขอทั้ง 2 ครั้ง · ข้อตรวจ set_part เหมือนเดิม · เส้นทาง `auto` มีเทสต์ของหัวหน้าใน `tests/test_gis_ldd_declare.py` (ทั้งตรวจได้ ตรวจไม่ได้ได้ 422 มี .cpg และไม่มี .cpg) |

รายละเอียดเพิ่มเติมและ log การ cherry-pick: `c32-conflicts.md`, `logs/c32-cherry-pick.log`

## ผลเทสต์ (แต่ละแถวระบุ HEAD)
env ทุกชุด: Windows 11 · `core.autocrlf=true` · node v22.17.0 · vitest 2.1.9 · Python 3.11.9 · pytest 9.0.3 · `$py` = `<gis-w5-work>\venv-c22\Scripts\python.exe` · `PYTHONDONTWRITEBYTECODE=1` · `GIS_NATIVE_RUNTIME` ไม่ได้ตั้ง · หัว log ทุกไฟล์มีคำสั่ง, cwd, HEAD และ env

| ชุด | cwd | คำสั่ง | HEAD | ผล | log |
|---|---|---|---|---|---|
| frontend ทั้งหมด | `<green-area-c17>\green-area-frontend` | `npx vitest run` | `a28e3bd` | ผ่าน 483/483 (56 ไฟล์) | `logs/c32-vitest.log` |
| backend ทั้งหมด (ก่อนแก้เทสต์) | `<green-area-c17>\green-area-backend` | `$py -m pytest -q -rs -p no:cacheprovider` | `a28e3bd` | ผ่าน 2,320 · ข้าม 81 · ล้ม 3 | `logs/c32-backend.log` |
| backend ทั้งหมด (หลังแก้เทสต์) | `<green-area-c17>\green-area-backend` | `$py -m pytest -q -rs -p no:cacheprovider` | `579558c` | ผ่าน 2,321 · ข้าม 81 · ล้ม 2 | `logs/c32-backend-after-testfix.log` |
| backend ทั้งหมด (หลังเพิ่มเทสต์ `ca06516`) | `<green-area-c17>\green-area-backend` | `$py -m pytest -q -rs -p no:cacheprovider` | `ca06516` | ผ่าน 2,322 · ข้าม 81 · ล้ม 2 (CRLF 2 ข้อเดิม) | `logs/c32-backend-after-combined-test.log` |
| 2 ข้อ CRLF รันแยก | `<scratchpad>\c32-lf-a28e3bd\green-area-backend` (สำเนา LF) | `$py -m pytest -q -p no:cacheprovider "<2 node id ด้านล่าง>"` | `a28e3bd` | ผ่าน 2/2 | `logs/c32-backend-crlf-rerun.log` |

- **ข้าม 81 ข้อ:** ต้องใช้ Linux 80 ข้อ (`test_gee_credential_boundary`, `test_gee_execution_safety`) และต้องใช้ pinned runtime 1 ข้อ (`test_ldd_policy_native`, ต้องตั้ง `GIS_NATIVE_RUNTIME=pinned`) ตามบรรทัด SKIPPED ใน log
- **ล้ม 2 ข้อที่เหลือ (CRLF):** `tests/test_source_integrity.py::test_v2_binding_ignores_comments_docstrings_and_unrelated_code[gee_utils.py-<lambda>2]` และ `[routers/lst.py-<lambda>1]`
  - เทสต์แก้ไฟล์โดยหา byte แบบ LF แต่ checkout บน Windows (`core.autocrlf=true`) เป็น CRLF เงื่อนไขก่อนทดสอบจึงไม่เป็นจริง · เป็นข้อเดียวกับที่ล้มใน C25-2/C28 บน gis-unlock ล้วน
  - รันแยกบนสำเนาไฟล์จาก blob ของ commit เดียวกัน (ดึงด้วย `git cat-file --batch` ไม่ได้ checkout ไม่ได้แก้ config) ผ่าน 2/2
  - ไฟล์ทั้งสองและไฟล์เทสต์ไม่เปลี่ยนระหว่าง `a28e3bd` กับ `ca06516` ผลรันแยกจึงใช้กับ HEAD ได้
- ระหว่างแก้ conflict รันเทสต์เฉพาะส่วนก่อน `--continue`: `GisManagement.test.js` 56/56 · `tests/test_gis_ldd_declare.py` 28 passed · หลังแก้ข้อ 6: `tests/test_ldd_upload_api.py` 69 passed · หลังเพิ่มเทสต์ `ca06516`: 70 passed
- ไม่มีข้อที่ล้มเพราะเวลา

## ภาพหน้าจอ ก่อนแก้ / หลัง C32 ข้อ 1 (T0 ในเครื่อง · ข้อมูลสังเคราะห์ · ไม่แต่งภาพ)
- ภาพหน้าจอจริงจาก browser ขนาด 760x900 แปลง JPG เป็น PNG โดยเปลี่ยนแค่ฟอร์แมต · ก่อนถ่ายทุกภาพค้นข้อความในหน้าแล้วไม่พบอีเมลหรือรูปแบบ key
- ข้อมูล: dataset "C27 ชุดสังเคราะห์ กรุงเทพฯ" (Bangkok Metropolis ปี 2023 · source label "C27 synthetic (not real LDD)") ที่มีใน T0 จาก C27 · ไม่ได้อัปโหลดเพิ่ม · ไม่ได้กดปุ่มเปิดใช้/ถอน/ย้อนกลับ
- ก่อนแก้: โค้ด tag C27 `bcc2915` · หลัง C32 ข้อ 1: `579558c` · ทั้งสองรอบใช้ขั้นตอนเดียวกัน (`c32-before-notes.md`, `c32-step1-notes.md`)
- ภาพชุด `c32-step1-*` เป็นภาพหลัง C32 ข้อ 1 เท่านั้น ไม่ใช่ภาพหลังแก้ของ C32 · **ภาพหลังแก้จริงจะถ่ายใหม่ที่ tag C32 หลังทำข้อ 3–8** ด้วยข้อมูลและขั้นตอนเดียวกับภาพก่อนแก้

| สถานะ | ข้อมูล / วิธีไปถึง | ก่อนแก้ | หลัง C32 ข้อ 1 | ต่างกันไหม |
|---|---|---|---|---|
| 1 หน้าแรก | หลังล็อกอิน officer แท็บ "ชุดข้อมูล" ยังไม่เลือกชุด | `c32-before-1-home.png` (140,212 B) | `c32-step1-1-home.png` (140,212 B) | ไม่ต่าง · ตรงกันทุก byte |
| 2 ฟอร์มอัปโหลด | เลือก dataset C27 → "อัปโหลด LDD ZIP" · ค่าเริ่มต้น · กดยกเลิก | `c32-before-2-upload-form.png` (175,447 B) | `c32-step1-2-upload-form.png` (232,614 B) | **ต่าง**: ช่อง CRS/Encoding ย้ายเข้าส่วนพับ "กำหนด CRS และ Encoding เอง" · ข้อความช่วยเหลือใหม่ · ตัวเลือกเดี่ยว/ชุดของ C27 อยู่ครบ |
| 2b (ภาพเพิ่ม) | ฟอร์มเดียวกัน เปิดส่วนพับ | — | `c32-step1-2b-upload-form-manual-open.png` (232,211 B) | CRS ค่าเริ่มต้น "อ่านจากไฟล์ .prj อัตโนมัติ (แนะนำ)" · Encoding "อ่านอัตโนมัติ (จาก .cpg หรือเดาจากตารางถ้าไม่มี .cpg)" |
| 3 รายงานไม่ผ่าน | ฉบับที่ 3 = part-c-broken.zip (1078 B · ไม่มี .prj) → "งานและรายงานฉบับนี้" → "ดูงานตรวจสอบ 1" | `c32-before-3-failed-report.png` (262,559 B) | `c32-step1-3-failed-report.png` (262,559 B) | ไม่ต่าง · ตรงกันทุก byte · "ไม่ผ่าน (Rejected)" รหัส "ขาดไฟล์ .prj" |
| 4 ขั้นเปิดใช้ | ฉบับที่ 1 = part-a.zip (2235 B) "ตรวจผ่านแล้ว" กับแผงปุ่มเปิดใช้ | `c32-before-4-activate.png` (204,329 B) | `c32-step1-4-activate.png` (204,329 B) | ไม่ต่าง · ตรงกันทุก byte |

ภาพ 1, 3, 4 ถ่ายแยกกันจริง (คนละรอบเดโม คนละบัญชีทดสอบ) แต่ 3 commit ของ C32 ข้อ 1 แก้ใน `GisManagement.js` เฉพาะฟอร์มอัปโหลด หน้าเหล่านี้จึงเหมือนเดิมทุกพิกเซล · SHA256 ทุกภาพอยู่ใน `screens/sha256.txt`

## C32 ข้อ 4–8 (15 ธ.ค. 2569)

แก้เฉพาะไฟล์ที่ prompt อนุญาต: `GisManagement.js`, `LddSetStatus.js`, `LddPreparedPreview.js`, `LddPublicationActions.js`, `PublishedLddSummary.js`, `utils/gisClient.js` และเทสต์ของไฟล์เหล่านี้ · ไม่ได้แก้ `styles/gis.css`, backend หรือไฟล์ของเว็บหลัก

| ข้อ | สิ่งที่ทำ | commit | ไฟล์ |
|---|---|---|---|
| 4 | ซ่อนเครื่องมือนักพัฒนา 4 อย่าง แสดงเฉพาะเมื่อ `VITE_GIS_DEV_TOOLS=true` · ไม่ลบโค้ด · เทสต์เดิม 4 ข้อที่ใช้เครื่องมือเหล่านี้ตั้ง flag ในเทสต์ · เพิ่มเทสต์ (ก) 5 ข้อ | `c752cfb` | `utils/gisClient.js` (`gisDevTools()`), `GisManagement.js`, `GisManagement.test.js`, `GisDevTools.test.js` (ใหม่) |
| 5 | ใช้คำไทยคำเดียวต่อหนึ่งความหมายตามตาราง · Lease/Worker ไม่แสดง · รหัสฉบับ รหัสงาน รหัสไฟล์ SHA256 Idempotency-Key ครั้งที่แก้ไข ย้ายเข้ากล่องพับ "รายละเอียดทางเทคนิค" (ปิดเป็นค่าเริ่มต้น) | `7c0dfb9` | `GisManagement.js`, `LddSetStatus.js`, `LddPreparedPreview.js`, `LddPublicationActions.js`, `PublishedLddSummary.js` |
| 6 | สถานะไม่มีคำอังกฤษในวงเล็บ (จำแนกผล 4 แบบ, หัวตาราง "ชื่อส่วน (set_part)" 2 ตาราง, ผลตรวจไฟล์ใน PublishedLddSummary) | `7c0dfb9` | เหมือนข้อ 5 |
| 7 | คำเตือน "ตรวจผ่านแล้วแต่ยังไม่ได้เปิดใช้" เหลือที่เดียว ข้างปุ่ม "เปิดใช้ LDD (Local)" · ลบข้อความทำนองเดียวกัน 10 จุด (รายการด้านล่าง) | `7c0dfb9` | `GisManagement.js`, `LddPreparedPreview.js`, `LddPublicationActions.js` |
| 8 | รายงานผลตรวจยังเห็นเหตุผลครบ (ปัญหาแต่ละรหัส, รหัสผลตรวจ, จำแนกผล, ส่วนที่ล้ม, ส่วนที่ถอน, สัดส่วนนอกเขต, รายละเอียดการตรวจ) เปลี่ยนแค่ถ้อยคำ · เพิ่มเทสต์ (ข) (ค) (จ) 3 ข้อ | `7c0dfb9` | `GisWording.test.js` (ใหม่) + เทสต์เดิมที่เปลี่ยนข้อความที่คาด |

commit อื่นในรอบเดียวกัน (งานค้างของ C27-2 และ C25-3 ไม่ใช่ C32): `55bef5b` เทสต์กันถอยหลังของแผงชุด · `0534d3f` ชื่อเทสต์ C25-3 มีข้อความไทย

### เครื่องมือที่ซ่อน (ข้อ 4)
| ใบงาน | สิ่งที่ซ่อนในโค้ด | เมื่อปิด flag |
|---|---|---|
| (ก) ข้อมูลจำลอง synthetic และงานจำลองแบบ Offline Synthetic | ตัวเลือก "ข้อมูลจำลอง (Offline Synthetic)" ในฟอร์มสร้างงานประมวลผล, ช่อง "ชุดข้อมูลจำลอง", หมายเหตุ "Offline Synthetic เท่านั้น" | ฟอร์มมีแค่แหล่งที่ backend เปิดให้ (GEE) · ถ้า backend ยังไม่เปิด GEE ฟอร์มขึ้น "ยังไม่มีแหล่งข้อมูลจริงที่พร้อมใช้" และกดส่งแล้วได้ข้อความเตือน ไม่มีการส่งงานจำลอง |
| (ข) การเลือก fixture | ปุ่ม "สร้าง Edition" และข้อความ "การสร้างฉบับด้วย Manifest…" ในกล่องเทคนิคของชุดข้อมูล (ทางเข้าเดียวของหน้าต่างที่บอกให้วาง Manifest ของ Fixture) | ไม่เห็น |
| (ค) ช่องวาง Manifest | ปุ่ม "แก้ Manifest" ของฉบับร่างข้อมูลจำลอง (ทางเข้าอีกทางของช่อง Manifest) | ไม่เห็น |
| (ง) การเทียบวิธี V1 กับ V2 | ข้อความ "ฉบับ V1 แสดงเพื่อความเข้ากันได้ Worker Native ปัจจุบันรองรับเฉพาะ V2…" | ไม่เห็น |

- อ่าน flag ตอน render (`gisDevTools(env = import.meta.env)`) เทสต์จึงใช้ `vi.stubEnv('VITE_GIS_DEV_TOOLS', 'true')` และ `vi.unstubAllEnvs()` หลังแต่ละข้อ
- เทสต์เดิมที่ตั้ง flag: "offline processing requires backend readiness…", "without backend GEE readiness there is no source selector…", "V1 metadata is preserved but not dispatched to V2 worker", "edition JSON is validated before review…" · ไม่ได้เปลี่ยนสิ่งที่ตรวจ

### ส่วนที่เสนอให้ซ่อนเพิ่ม (ยังคงไว้ตามคำสั่ง)
- ปุ่ม "สำเนาฉบับ" และ "ส่งตรวจสอบข้อมูลจำลอง" ของฉบับข้อมูลจำลองที่มีอยู่แล้ว
- งานข้อมูลจำลองที่สร้างไว้แล้วในรายการประมวลผล และรายงาน "ผลประมวลผลจากข้อมูลจำลอง" ของงานเหล่านั้น (15 ธ.ค. แปลเป็นไทยแล้ว แต่ยังแสดงตามคำสั่ง)
- หมายเหตุ "ผลประมวลผลจากข้อมูลจำลอง —…" ของฉบับ schema 3
- "Metadata V…" และ "Fixture:" ในกล่องรายละเอียดทางเทคนิคของฉบับ
- บรรทัดสถิติที่เป็นชื่อคีย์อังกฤษ (`feature_count:`, `mean:` ฯลฯ) และรายการ checks ในรายงาน
- ชื่อ operation ภาษาอังกฤษในประวัติฉบับ

### คำเดิม → คำใหม่ที่ใช้จริง
| คำเดิม (ที่อยู่) | คำใหม่ |
|---|---|
| Lease หมดอายุ (สถานะ expired) · Worker ขาดการติดต่อ (lease_expired) | ระบบขาดการติดต่อระหว่างตรวจ กรุณาลองใหม่ |
| Worker หยุดทำงานระหว่างประมวลผล (รายงาน GEE) | ระบบขาดการติดต่อระหว่างประมวลผล กรุณาลองใหม่ |
| งานที่รออยู่จะเริ่มเมื่อ Worker พร้อม | งานที่รออยู่จะเริ่มเมื่อระบบพร้อมตรวจสอบ |
| Worker ทำต่อได้เมื่อปิดหน้าเว็บ ไม่มีการเปิดใช้ Edition อัตโนมัติ (แท็บงาน) | ระบบตรวจสอบต่อแม้ปิดหน้าเว็บ |
| Worker ทำงานต่อเมื่อปิดหน้าเว็บ (ประมวลผล) | ระบบประมวลผลต่อแม้ปิดหน้าเว็บ |
| รอ Worker (สถานะเตรียมข้อมูล) | รอระบบเตรียมข้อมูล |
| ระบบจะลองใหม่ตามงบ Retry | ระบบจะลองใหม่เองตามจำนวนครั้งที่กำหนด |
| ไม่ผ่าน (Rejected) · ต้องตรวจสอบก่อนใช้ (Review Required) · ผ่านพร้อมข้อสังเกต (Accepted with Warnings) · ผ่าน (Accepted) | ไม่ผ่าน · ต้องตรวจสอบก่อนใช้ · ผ่านพร้อมข้อสังเกต · ผ่าน |
| ชื่อส่วน (set_part) (ฟอร์มอัปโหลด, ข้อความเตือน) | ชื่อส่วนของชุด |
| ชื่อส่วน (set_part) (หัวตารางแผงชุด 2 ตาราง) | ส่วนของชุด |
| Field Profile (รายละเอียดการตรวจ, ข้อความปัญหา 2 รหัส) | รูปแบบตารางของไฟล์ |
| Attributes / Field (ข้อความปัญหา) | คอลัมน์ |
| SHA256 ของไฟล์ไม่ตรงกับต้นฉบับ | ไฟล์ไม่ตรงกับต้นฉบับที่บันทึกไว้ |
| กำลังโหลด Dataset… · แก้ชื่อ Dataset · สร้าง Dataset (ข้อความรายการว่าง) | กำลังโหลดชุดข้อมูล… · แก้ชื่อชุดข้อมูล · สร้างชุดข้อมูล |
| Dataset / Jobs · Datasets: · Jobs: · Editions (กล่องจำนวนรายการ) | ชุดข้อมูล · งานตรวจสอบ · ฉบับ |
| Dataset ID · Edition ID · Job ID · File ID · Revision | รหัสชุดข้อมูล · รหัสฉบับ · รหัสงาน · รหัสไฟล์ · ครั้งที่แก้ไข (อยู่ในกล่องรายละเอียดทางเทคนิค) |
| หัวกล่อง: ตัวเลือกเพิ่มเติมและข้อมูลทางเทคนิค · ข้อมูลทางเทคนิคของฉบับ · ข้อมูลทางเทคนิคของงานและฉบับ · รหัสฉบับข้อมูล · รหัสงานและฉบับ · รายละเอียดคำสั่งและรหัสอ้างอิง · ต้นฉบับและผลตรวจ (GeoTIFF) · ข้อมูลอ้างอิงผลที่เตรียมไว้ | รายละเอียดทางเทคนิค |
| หัวกล่อง: ข้อมูลไฟล์ต้นฉบับ (มีรหัสไฟล์และ SHA256) | รายละเอียดทางเทคนิคของไฟล์ต้นฉบับ |
| ผล: … · ไฟล์อัปโหลด: <รหัส> / Fixture: <รหัส> (รายงาน) | ผล: … · รหัสไฟล์อัปโหลด / ชุดข้อมูลทดสอบ ย้ายเข้ากล่อง |
| คอลัมน์ "ฉบับข้อมูล" (รหัสฉบับ) ในตารางแผงชุด 2 ตาราง | ย้ายเป็นรายการในกล่องรายละเอียดทางเทคนิคใต้ตาราง |
| … · Dataset Revision n (หน้าต่างยืนยันการอัปโหลด) | ย้ายเข้ากล่อง "ครั้งที่แก้ไขของชุดข้อมูล" |
| Backend จะตรวจสิทธิ์ Revision และสถานะล่าสุดอีกครั้ง | Backend จะตรวจสิทธิ์และสถานะล่าสุดอีกครั้ง |
| ลองคำสั่งเดิม…เพื่อใช้ Idempotency-Key เดิม ห้ามสร้างรายการใหม่ซ้ำก่อนตรวจสถานะ | ลองคำสั่งเดิมจากหน้าต่างนี้ ระบบจะรู้ว่าเป็นคำสั่งเดิมและไม่สร้างรายการซ้ำ… (คำว่า Idempotency-Key อยู่ในกล่อง) |
| ลองคำสั่งเดิมด้วย Key เดิม (แถบคำสั่งที่ยังไม่ทราบผล) | ลองคำสั่งเดิมอีกครั้ง |
| Local/Test (GeoTIFF: ฟอร์ม, ชื่อหน้าต่าง, หมายเหตุฉบับ, หัวรายงาน) | ใช้ทดสอบในเครื่องเท่านั้น |
| ผล Validation: ผ่าน · ไม่เปิดใช้ ไม่ Publish และไม่เปลี่ยน Cache | ผลตรวจสอบ: ผ่าน · ยังไม่ใช่ผลวิเคราะห์ และไม่เปลี่ยนข้อมูลที่ระบบใช้อยู่ |
| UUID ผู้ใช้ Local · บัญชี Local · Admin (ส่วนเจ้าหน้าที่) | UUID ผู้ใช้ในระบบ · บัญชีในระบบ · ผู้ดูแลระบบ |
| Admin · Local LDD เท่านั้น (แผงเปิดใช้ LDD) | ผู้ดูแลระบบ · LDD ในเครื่องเท่านั้น |
| กำลังเปิดใช้ฉบับนี้ | ฉบับนี้ใช้งานอยู่ |
| Withdrawn เป็นสถานะปลายทาง… Rollback… | ฉบับที่ถอนแล้วจะกลับมาใช้อีกไม่ได้ ระบบเก็บไฟล์เดิมไว้ และย้อนกลับมาฉบับที่ถอนแล้วไม่ได้ |
| เปิดใช้ฉบับใน / ถอนฉบับใน Synthetic Sandbox | เปิดใช้ฉบับใน / ถอนฉบับใน Sandbox |
| Local Preview เท่านั้น — ยังไม่เปิดใช้บน Dashboard | ตัวอย่างข้อมูลที่เตรียมไว้ ใช้ตรวจทานในเครื่องเท่านั้น |
| Feature (ตัวอย่างข้อมูล 3 จุด) · Geometry เกินขอบเขต Preview | แปลง · รูปแปลงเกินขอบเขตตัวอย่าง |
| Attempts: · Method: | จำนวนครั้งที่ลอง: · วิธีคำนวณ: (อยู่ในกล่อง) |
| เตรียม Geometry และ Summary ของ LDD · ตรวจไฟล์ผลลัพธ์จริงด้วย Trusted Verifier (ชื่อคำสั่ง) | เตรียมรูปแปลงและสรุปพื้นที่ของ LDD · ตรวจไฟล์ผลลัพธ์จริง |
| ผลในส่วน Offline Synthetic มาจากข้อมูลจำลอง… (แบนเนอร์บนสุด) | ผลประมวลผลจากข้อมูลจำลองไม่ใช่ผลดาวเทียมหรือค่าของพื้นที่จริง |
| PublishedLddSummary: Edition · ผลตรวจไฟล์: ผ่าน (accepted) | ฉบับ · ผลตรวจไฟล์: ผ่าน |

### คำเตือนที่ลบ (ข้อ 7)
แบนเนอร์บนสุด "ตรวจผ่านไม่ได้เปิดใช้ข้อมูลอัตโนมัติ" · หน้าเริ่มต้น "การตรวจผ่านไม่เปิดใช้ข้อมูลโดยอัตโนมัติ" · รายละเอียดชุด "ผลตรวจผ่านยังไม่เท่ากับการเปิดใช้งาน" · ขั้นต่อไปของฉบับ "ฉบับนี้ไม่ได้เปิดใช้อัตโนมัติ" · ฟอร์มอัปโหลด "ไม่เปิดใช้อัตโนมัติ" · แท็บงาน "ไม่มีการเปิดใช้ Edition อัตโนมัติ" · ตัวอย่างข้อมูล "ยังไม่เปิดใช้บน Dashboard" · GeoTIFF 3 จุด (ฟอร์ม, หมายเหตุฉบับ, รายงาน) · แผงเปิดใช้ LDD "ยังไม่ได้เปิดใช้ฉบับนี้" กลายเป็นคำเตือนเดียว "ตรวจผ่านแล้วแต่ยังไม่ได้เปิดใช้"
- คงป้ายสถานะชุด "ยังไม่เปิดใช้ข้อมูล" และ "ยังไม่เปิดใช้" ในรายการชุดข้อมูล เพราะบอกว่าชุดยังไม่มีฉบับที่ใช้งาน ไม่ใช่คำเตือนเรื่องฉบับที่ตรวจผ่าน

### เทสต์เดิมที่เปลี่ยนข้อความที่คาด (ความเข้มเท่าเดิม)
| เทสต์ (ไฟล์) | เดิม | ใหม่ |
|---|---|---|
| LDD report separates accepted, warnings, review and rejected ×4 (`GisManagement.test.js`) | `จำแนกผล: ผ่าน (Accepted)` / `ผ่านพร้อมข้อสังเกต (Accepted with Warnings)` / `ต้องตรวจสอบก่อนใช้ (Review Required)` / `ไม่ผ่าน (Rejected)` | `จำแนกผล: ผ่าน` / `ผ่านพร้อมข้อสังเกต` / `ต้องตรวจสอบก่อนใช้` / `ไม่ผ่าน` |
| a plus-separated composite code… · an ANSI 874 .cpg… | `จำแนกผล: ผ่านพร้อมข้อสังเกต (Accepted with Warnings)` | `จำแนกผล: ผ่านพร้อมข้อสังเกต` |
| GeoTIFF report separates file validation from analysis and activation | `รายงาน GeoTIFF — Local/Test` · `/ผล Validation: ผ่าน/` มี `ไม่เปลี่ยน Cache` | `รายงาน GeoTIFF — ใช้ทดสอบในเครื่องเท่านั้น` · `/ผลตรวจสอบ: ผ่าน/` มี `ไม่เปลี่ยนข้อมูลที่ระบบใช้อยู่` |
| shows real API page counts… | `/Datasets: 1/` | `/ชุดข้อมูล: 1 ·/` |
| empty/error states never invent counts | `/Datasets: —/` (2 ครั้ง) | `/ชุดข้อมูล: — ·/` (2 ครั้ง) |
| retry reads current edition… | `Lease หมดอายุ` | `ระบบขาดการติดต่อระหว่างตรวจ กรุณาลองใหม่` |
| officer grant/revoke… | label `UUID ผู้ใช้ Local` | label `UUID ผู้ใช้ในระบบ` |
| edition JSON is validated before review… | คลิก `ตัวเลือกเพิ่มเติมและข้อมูลทางเทคนิค` | คลิกกล่อง `รายละเอียดทางเทคนิค` แรกในรายละเอียดชุด (+ ตั้ง flag ตามข้อ 4) |
| dataset-centered workflow hides identifiers… | มีข้อความ `ข้อมูลทางเทคนิคของฉบับ` | ในการ์ดฉบับมีกล่อง `รายละเอียดทางเทคนิค` |
| single LDD upload sends query without set_part | ไม่มี label `ชื่อส่วน (set_part)` | ไม่มี label `ชื่อส่วนของชุด` |
| set LDD upload sends set_part… | label `ชื่อส่วน (set_part)` · ข้อความเตือนมี `set_part` | label `ชื่อส่วนของชุด` · ข้อความเตือนมี `ชื่อส่วนของชุด` |
| verified geometry preserves holes… (`LddPreparedPreview.test.js`) | `/Local Preview เท่านั้น/` | `/ใช้ตรวจทานในเครื่องเท่านั้น/` |
| inactive edition… (`LddPublicationActions.test.js`) | `ยังไม่ได้เปิดใช้ฉบับนี้ · ไม่เปลี่ยน NDVI/LST` | `ตรวจผ่านแล้วแต่ยังไม่ได้เปิดใช้` และ `/ไม่เปลี่ยน NDVI\/LST/` |
| active edition… (`LddPublicationActions.test.js`) | `กำลังเปิดใช้ฉบับนี้ · ไม่เปลี่ยน NDVI/LST` | `ฉบับนี้ใช้งานอยู่` และ `/ไม่เปลี่ยน NDVI\/LST/` |

ไม่ได้ลบหรือข้ามเทสต์ใด ทั้งของหัวหน้าและของเรา

### เทสต์ที่เพิ่ม
| เทสต์ | ไฟล์ | ตรวจอะไร |
|---|---|---|
| (ก) 5 ข้อ | `GisDevTools.test.js` | ค่าเริ่มต้นไม่เห็นเครื่องมือ 4 อย่าง (ฟอร์มประมวลผลส่งงานจำลองไม่ได้) · ตั้ง flag แล้วเห็นครบ |
| (ข) | `GisWording.test.js` | ทั้งหน้ามี "ตรวจผ่านแล้วแต่ยังไม่ได้เปิดใช้" ครั้งเดียว อยู่ใน section เดียวกับปุ่ม "เปิดใช้ LDD (Local)" · ไม่มีคำเตือนเดิม 8 แบบ |
| (ค) | `GisWording.test.js` | ปิด flag แล้วข้อความนอกกล่อง "รายละเอียดทางเทคนิค" และนอกส่วนเจ้าหน้าที่ GIS ไม่มีคำต้องห้าม 13 คำ (ตรวจทั้งตัวพิมพ์ใหญ่และเล็ก) และสถานะไทยไม่มีวงเล็บอังกฤษ · 7 สถานะ: หน้าแรก, รายละเอียดชุด (เปิดตัวอย่างข้อมูล + แผงชุด + แผงเปิดใช้), ฟอร์มอัปโหลดแบบชุด, หน้าต่างยืนยัน, รายงานผลตรวจที่ไม่ผ่าน, งานและรายงาน |
| (จ) | `GisWording.test.js` | รายงานไม่ผ่านและแผงชุดยังเห็นเหตุผลครบนอกกล่องเทคนิค: จำแนกผล, รหัสผลตรวจ, ปัญหาแต่ละรหัส, ผลรายแปลง, พื้นที่นอกเขต, ส่วนที่ล้ม + รหัส + บล็อกชุด, ส่วนที่ถอน, สัดส่วนนอกเขตทั้งชุด |

- พิสูจน์ว่าเทสต์ใหม่ (ข) (ค) (จ) จับปัญหาได้: รันบน `c752cfb` (ก่อนแก้ถ้อยคำ) ใน worktree แยก ล้ม 3/3 (`logs/c32-wording-tests-c752cfb.log`) และผ่าน 3/3 บนโค้ดใหม่

### ผลเทสต์ท้ายรอบ
| ชุด | cwd | คำสั่ง | HEAD | ผล | log |
|---|---|---|---|---|---|
| frontend ทั้งหมด | `<green-area-c17>\green-area-frontend` | `npx vitest run` | `7c0dfb9` | ผ่าน 495/495 (61 ไฟล์) | `logs/c32-vitest-items4-8.log` |
| backend ทั้งหมด | `<green-area-c17>\green-area-backend` | `$py -m pytest -q -rs -p no:cacheprovider` | `7c0dfb9` | ผ่าน 2,322 · ข้าม 81 (Linux 80, pinned runtime 1) · ล้ม 2 = ข้อ CRLF เดิมใน `test_source_integrity` (`gee_utils.py`, `routers/lst.py`) · 3 ไฟล์นี้ไม่เปลี่ยนตั้งแต่ `a28e3bd` ผลรันแยกบนสำเนา LF 2/2 (`logs/c32-backend-crlf-rerun.log`) จึงยังใช้ได้ · รอบนี้ไม่ได้แก้ backend | `logs/c32-backend-items4-8.log` |

## รอบ 4 (15 ธ.ค. 2569): ปิดช่องโหว่ข้อ 5–8 และข้อ 3 เรียงหน้าเป็น 4 ขั้น

| ส่วน | สิ่งที่ทำ | commit | ไฟล์ |
|---|---|---|---|
| A1 | ส่วนประมวลผล NDVI/LST แก้ถ้อยคำอย่างเดียว: ย่อหน้าแรกพูดถึงข้อมูลจำลองเฉพาะเมื่อเปิด flag · ชื่อแหล่งข้อมูลในรายการงาน ชื่อหน้าต่างลองใหม่ หัวรายงาน ข้อความ "ไม่มี Candidate Result" ใช้ "ข้อมูลจำลอง" / "ผลประมวลผล" · Fixture, SHA256, รุ่นประมวลผล และประวัติคำสั่งย้ายเข้ากล่อง "รายละเอียดทางเทคนิค" · หมายเหตุฉบับ schema 3 เป็นไทย · งานจำลองที่มีอยู่ยังแสดงตามเดิม · "Backend" ทั้งหน้าใช้ "ระบบหลังบ้าน" คำเดียว | `eaa4992` | `GisManagement.js` |
| A2 | ส่วน GeoTIFF แก้เฉพาะข้อความที่ผู้ใช้เห็น ไม่แตะตรรกะ | `eaa4992` | `GeoTiffPreparedPreview.js`, `GeoTiffPublicationActions.js` (ไฟล์ที่หน้านี้ import โดยตรง) และ `GeoTiffReport`/ฟอร์มอัปโหลด GeoTIFF ใน `GisManagement.js` |
| A3 | ขยายเทสต์ (ค): แท็บประมวลผล (รายการงาน GEE + ข้อมูลจำลอง, เปิดรายละเอียดงานจำลองพร้อมประวัติ และงาน GEE) และ GeoTIFF (ตัวอย่างที่เตรียมแล้ว แผงเปิดใช้ ฟอร์มอัปโหลด รายงานไม่ผ่าน) | `eaa4992` | `GisWording.test.js` |
| 3 | หน้าแท็บชุดข้อมูลเริ่มด้วยรายการ 4 ขั้น มีเลขขั้นและชื่อขั้น · แต่ละส่วนของหน้ามีป้ายขั้น (ขั้น 1 รายการชุดข้อมูล · ขั้น 2 ปุ่มอัปโหลดในรายละเอียดชุด · ขั้น 3 แผงชุดและฉบับ และแท็บงานและรายงาน · ขั้น 4 แผงเปิดใช้ LDD) · คำเตือนอยู่ในขั้น 4 ข้างปุ่มเปิดใช้ที่เดียว · ซ่อนช่องเดือนเมื่อเลือก "Shapefile LDD รายปี" · แท็บเจ้าหน้าที่ GIS และประมวลผล NDVI/LST อยู่ต่อจากขั้นเดิม ไม่เปลี่ยน · ไม่เพิ่มหน้าและไม่เปลี่ยนคำขอที่ส่ง | `a87c28d` | `GisManagement.js`, `LddPublicationActions.js`, `styles/gis.css`, `GisManagement.test.js`, `GisWording.test.js` |

### ทำไมแก้ไฟล์ GeoTIFF ทั้งที่ไม่อยู่ในรายชื่อไฟล์
- ใบงานขัดกันเอง: ข้อ 3 สั่งให้ส่วน GeoTIFF "แก้คำตามข้อ 5 และ 6" แต่รายชื่อไฟล์ที่แก้ได้ไม่มีไฟล์ GeoTIFF
- เลือกแก้เฉพาะข้อความที่ผู้ใช้เห็นใน 2 ไฟล์ที่หน้านี้เรียกใช้โดยตรง (`GeoTiffPreparedPreview.js`, `GeoTiffPublicationActions.js`) ตามที่ผู้ใช้สั่งในแชต 15 ธ.ค. เพราะถ้าไม่แก้ หน้าเดียวกันจะมีคำสองชุดต่อหนึ่งความหมาย และเทสต์ (ค) ไม่ผ่านในหน้าชุดข้อมูล GeoTIFF
- ไม่แตะตรรกะ: ไม่เปลี่ยนเงื่อนไขแสดงปุ่ม คำขอ หรือ body · ชื่อคำสั่งของแผงเปิดใช้ GeoTIFF (`เปิดใช้ GeoTIFF Local โดย…`, `ถอนฉบับ GeoTIFF แบบถาวร…` ฯลฯ) **คงเดิม** เพราะถูกส่งเป็น `reason` ใน body · `aria-label` ของสองแผงคงเดิม (ผู้ใช้ไม่เห็น และเป็นชื่อที่เทสต์ใช้หา)
- ตารางสถานะเตรียมข้อมูล GeoTIFF ใช้ป้ายไทยชุดเดียวกับ LDD (ถ้าเจอสถานะที่ไม่รู้จักยังแสดงรหัสเดิม)
- `PublishedGeoTiffPanel.js` (แผนที่หลัก) ไม่ได้แก้ เพราะหน้านี้ไม่ได้เรียกใช้

### คำเดิม → คำใหม่ (รอบ 4 · 15 ธ.ค.)
| คำเดิม (ที่อยู่) | คำใหม่ |
|---|---|
| เลือกแหล่งข้อมูลได้เมื่อ Backend พร้อม: Offline Synthetic ใช้พิกเซลทดสอบ 4 จุด… ส่วน Google Earth Engine… (ย่อหน้าแรก ProcessingPanel) | เลือกแหล่งข้อมูลได้เมื่อระบบหลังบ้านพร้อม: Google Earth Engine… · ประโยคข้อมูลจำลองขึ้นเฉพาะเมื่อเปิด flag ("ข้อมูลจำลองใช้พิกเซลทดสอบ 4 จุด…") |
| Offline Synthetic (แหล่งข้อมูลในรายการงานประมวลผล) | ข้อมูลจำลอง |
| ลองประมวลผล Offline Synthetic ใหม่ (ชื่อหน้าต่างลองใหม่) | ลองประมวลผลข้อมูลจำลองใหม่ |
| Offline Synthetic / รอตรวจทาน… (รายละเอียดงาน) | ข้อมูลจำลอง / รอตรวจทาน… |
| Candidate / Offline Synthetic (หัวรายงาน) | ผลประมวลผลจากข้อมูลจำลอง |
| ไม่มีพิกเซลที่ใช้ได้ จึงไม่มี Candidate Result | ไม่มีพิกเซลที่ใช้ได้ จึงไม่มีผลประมวลผล |
| ผลนี้ไม่ตรงกับโหมด Offline ที่อนุญาต | ผลนี้ไม่ตรงกับโหมดข้อมูลจำลองที่อนุญาต |
| ไม่มีการ Publish หรือเปลี่ยน Cache (รายงานข้อมูลจำลอง) | ไม่เผยแพร่และไม่เปลี่ยนข้อมูลที่ระบบใช้อยู่ |
| Scale … m · Source Resolution … m | ขนาดพิกเซลที่ใช้ … m · ความละเอียดต้นฉบับ … m |
| กล่อง "แหล่งข้อมูลและรุ่นประมวลผล" (รายงานจำลองและ GEE) · "รหัสงานประมวลผล" · "ประวัติคำสั่งและ Audit" | รายละเอียดทางเทคนิค · รายละเอียดทางเทคนิค (รหัสงาน: …) · รายละเอียดทางเทคนิคของประวัติคำสั่ง |
| Offline Synthetic Candidate — … (หมายเหตุฉบับ schema 3) | ผลประมวลผลจากข้อมูลจำลอง — … |
| ข้อมูลจำลอง (Offline Synthetic) · Offline Synthetic เท่านั้น (ฟอร์ม เมื่อเปิด flag) | ข้อมูลจำลอง · ข้อมูลจำลองเท่านั้น |
| Backend (ฟอร์มประมวลผล, หน้าต่างยืนยัน, ข้อความหลังบันทึก, สถานะส่งไฟล์, ตรวจสิทธิ์) | ระบบหลังบ้าน |
| ขอย้อนกลับฉบับ (Backend ตรวจประวัติและสิทธิ์) · ขอลองตรวจสอบใหม่ (Backend ตรวจสิทธิ์อีกครั้ง) (ชื่อหน้าต่าง) | ขอย้อนกลับฉบับ · ระบบหลังบ้านตรวจประวัติและสิทธิ์อีกครั้ง · ขอลองตรวจสอบใหม่ · ระบบหลังบ้านตรวจสิทธิ์อีกครั้ง |
| Scientific Profile (ฟอร์มอัปโหลด GeoTIFF) · Profile (รายงาน GeoTIFF และข้อความปัญหา 5 รหัส) | ชนิดค่าในไฟล์ |
| ผลนี้ใช้ดูอย่างเดียว ยังไม่เปิดใช้เป็นข้อมูลของ Dashboard (ฟอร์ม GeoTIFF) | ผลนี้ใช้ดูอย่างเดียว (ข้อ 7) |
| CRS · Bands · Resolution · Data Type · NoData · Units · Output Units (รายงาน GeoTIFF) | ระบบพิกัด · แบนด์ · ความละเอียด · ชนิดข้อมูล · ค่าที่หมายถึงไม่มีข้อมูล · หน่วย · หน่วยผลลัพธ์ |
| …เกินขีดจำกัด Local · Metadata ของไฟล์เกินขีดจำกัด · File ID | …เกินขีดจำกัดของการทดสอบในเครื่อง · ข้อมูลกำกับของไฟล์เกินขีดจำกัด · รหัสไฟล์ |
| Local Preview เพื่อการตรวจทาน — ยังไม่ Publish หรือเปิดใช้บน Dashboard | ตัวอย่างข้อมูลที่เตรียมไว้ ใช้ทดสอบในเครื่องเท่านั้น |
| ข้อมูล Ready Profile ที่อัปโหลด ไม่เทียบเท่า GEE Pipeline… · ข้อมูลอัปโหลด Ready Profile ไม่ใช่ผลวิเคราะห์ GEE | ไฟล์สำเร็จรูปที่อัปโหลด ไม่เทียบเท่า GEE รายปีหรือรายเดือนของระบบ · ไฟล์สำเร็จรูปที่อัปโหลดไม่ใช่ผลวิเคราะห์ GEE |
| ปิด Preview GeoTIFF | ปิดตัวอย่าง GeoTIFF |
| Native Validation: … / ต้องตรวจ Validation ก่อน | ผลตรวจสอบไฟล์: … / ต้องตรวจสอบไฟล์ก่อน |
| Prepare/Verification: <รหัสสถานะ> · Attempts n | สถานะเตรียมข้อมูล: <ป้ายไทย> · จำนวนครั้งที่ลอง n |
| เตรียม Raster และ Summary ของ GeoTIFF · ตรวจ Raster และ Summary ด้วย Trusted Verifier (ชื่อคำสั่ง) | เตรียมภาพและสรุปค่าของ GeoTIFF · ตรวจไฟล์ผลลัพธ์จริงของ GeoTIFF |
| Method … · Edition … (บรรทัดที่มองเห็น) · กล่อง "Footprint, Affine Transform และที่มาของ Artifact" | ย้ายเข้ากล่อง "รายละเอียดทางเทคนิค" (วิธีคำนวณ · รหัสฉบับ · ข้อมูลกำกับทั้งหมด) |
| Preview สุ่มตำแหน่งแบบ nearest สูงสุด64×64… พิกเซล NoData โปร่งใส | ภาพตัวอย่างย่อสูงสุด 64×64 พิกเซล… พิกเซลที่ไม่มีข้อมูลแสดงเป็นโปร่งใส |
| สถิติจาก Raster… · Mean / Min / Max · Valid / NoData / Total · CRS / Resolution · Profile / Units · NoData / Kelvin conversion | สถิติจากภาพ… · ค่าเฉลี่ย / ต่ำสุด / สูงสุด · พิกเซลที่ใช้ได้ / ไม่มีข้อมูล / ทั้งหมด · ระบบพิกัด / ความละเอียด · ชนิดค่าในไฟล์ / หน่วย · ค่าที่หมายถึงไม่มีข้อมูล / จำนวนครั้งที่แปลงเคลวิน |
| Footprint ของไฟล์ · Valid pixels | ขอบเขตของไฟล์ · พิกเซลที่ใช้ได้ |
| Local Published GeoTIFF · … · กำลังเปิดใช้ฉบับนี้ / ยังไม่ได้เปิดใช้ฉบับนี้ | GeoTIFF ใช้ทดสอบในเครื่องเท่านั้น · … · ฉบับนี้ใช้งานอยู่ / ยังไม่ได้เปิดใช้ |
| มี Certificate ใน Catalog — … · ต้อง Prepare และ Trusted Verify ก่อน | มีใบรับรองผลเตรียมข้อมูลในระบบแล้ว — … · ต้องเตรียมข้อมูลและตรวจไฟล์ผลลัพธ์จริงก่อน |
| เดือน GeoTIFF (0 = รายปี / LDD ใช้ 0 เสมอ) | เดือน GeoTIFF (0 = รายปี) และขึ้นเฉพาะเมื่อเลือก GeoTIFF (ข้อ 3) |

### ข้อ 3: ตรวจก่อนซ่อนช่องเดือน
- ในโค้ดตอนส่งฟอร์มสร้างชุดข้อมูล: `month: kind === 'ldd_shapefile' ? 0 : Number(values.month)` · LDD ส่งเดือน 0 เสมอโดยไม่อ่านช่องเดือน จึงซ่อนได้โดยคำขอไม่เปลี่ยน · เทสต์ (ง) ยืนยันว่า LDD ยังส่ง `month: 0` และ GeoTIFF ยังส่งค่าที่กรอก (`month: 3`)

### เทสต์เดิมที่เปลี่ยน (รอบ 4 · 15 ธ.ค. · ความเข้มเท่าเดิม)
| เทสต์ (ไฟล์) | เดิม | ใหม่ |
|---|---|---|
| GeoTIFF upload requires confirmation… (`GisManagement.test.js`) | label `Scientific Profile` | label `ชนิดค่าในไฟล์` |
| offline candidate cannot be presented as live GEE… | `Candidate / Offline Synthetic` | `ผลประมวลผลจากข้อมูลจำลอง` |
| 4 เทสต์ที่ตรวจว่า**ไม่มี**ข้อความหลังบันทึก (uncertain/failed command) | `queryByText(/Backend ยืนยันบันทึก/)` ไม่มี | `queryByText(/ระบบหลังบ้านยืนยันบันทึก/)` ไม่มี (เปลี่ยนตามข้อความจริง เพื่อไม่ให้ผ่านเพราะข้อความเปลี่ยน) |
| dataset-centered workflow hides identifiers… (ข้อ 3: ตำแหน่งเปลี่ยน) | list `ขั้นตอนจัดการชุดข้อมูล` อยู่ในรายละเอียดชุด | list ชื่อเดียวกันอยู่ใน tabpanel `ชุดข้อมูล` |
| C32-4 without the flag the processing form… (`GisDevTools.test.js`) | ตรวจว่า**ไม่มี** option `ข้อมูลจำลอง (Offline Synthetic)` | ตรวจว่า**ไม่มี** option `ข้อมูลจำลอง` (ชื่อจริงใหม่) |
| C32-4 with VITE_GIS_DEV_TOOLS=true… (`GisDevTools.test.js`) | note `Offline Synthetic เท่านั้น` | note `ข้อมูลจำลองเท่านั้น` |
| verified preview clearly remains unpublished… (`GeoTiffPreparedPreview.test.js`) | `/ยังไม่ Publish/` | `/ใช้ทดสอบในเครื่องเท่านั้น/` |
| unvalidated edition cannot enqueue | `/ต้องตรวจ Validation ก่อน/` | `/ต้องตรวจสอบไฟล์ก่อน/` |
| 3 เทสต์ใน `GeoTiffPublicationActions.test.js` | `/มี Certificate/` | `/มีใบรับรองผลเตรียมข้อมูล/` |
| C32-7 (b) (`GisWording.test.js`) | คำเตือนอยู่ section เดียวกับปุ่มเปิดใช้ | เพิ่ม: section เดียวกันมีป้าย `ขั้นที่ 4 · เปิดใช้ฉบับที่ตรวจผ่าน` (เข้มขึ้น) |

### เทสต์ที่เพิ่ม (รอบ 4 · 15 ธ.ค.)
| เทสต์ | ตรวจอะไร | บนโค้ดก่อนแก้ | บนโค้ดใหม่ |
|---|---|---|---|
| (ค) แท็บประมวลผล NDVI/LST | ข้อความนอกกล่องเทคนิคไม่มีคำต้องห้าม: รายการงาน (GEE + ข้อมูลจำลอง), รายละเอียดงานจำลอง (รายงาน + ประวัติรอบ + ประวัติคำสั่ง), รายละเอียดงาน GEE | `7c0dfb9` ล้ม: `processing list: "Synthetic" is visible` | ผ่าน |
| (ค) GeoTIFF | รายละเอียดชุด (ตัวอย่างที่เตรียมแล้ว + แผงเปิดใช้), ฟอร์มอัปโหลด, รายงานไม่ผ่าน | `7c0dfb9` ล้ม: `GeoTIFF dataset detail: "Edition" is visible` | ผ่าน |
| ข้อ 3: 4 ขั้นตามลำดับ | รายการมี "ขั้นที่ 1–4" + ชื่อขั้นตรงลำดับ · ป้ายขั้น 1→2→3→4 เรียงตามตำแหน่งบนหน้า · ปุ่มอัปโหลดอยู่ระหว่างขั้น 2 กับ 3 · ขั้น 4 อยู่ section เดียวกับปุ่มเปิดใช้ · แท็บงานมีป้ายขั้น 3 · ลำดับแท็บเหมือนเดิม | `eaa4992` ล้ม | ผ่าน |
| (ง) ช่องเดือน | ค่าเริ่มต้น LDD ไม่มีช่องเดือน · GeoTIFF NDVI/LST มี · สลับกลับ LDD หาย · GeoTIFF ส่งเดือนที่กรอก · LDD ส่ง 0 | `eaa4992` ล้ม | ผ่าน |
| (ข) ที่เข้มขึ้น | ดูแถวบน | `eaa4992` ล้ม | ผ่าน |

log: `logs/c32-partA-tests-7c0dfb9.log` (ล้ม 2/5) · `logs/c32-partA-tests-new.log` (ผ่าน 5/5) · `logs/c32-step-tests-old.log` (ล้ม 3/3) · `logs/c32-step-tests-new.log` (ผ่าน 3/3) · รันใน worktree แยก `gis-w7-work\wt-c752cfb` โดยคัดลอกไฟล์เทสต์ใหม่ไปวาง

### ผลเทสต์ท้ายรอบ 4 (15 ธ.ค.)
| ชุด | cwd | คำสั่ง | HEAD | ผล | log |
|---|---|---|---|---|---|
| frontend ทั้งหมด | `<green-area-c17>\green-area-frontend` | `npx vitest run` | `a87c28d` | ผ่าน 499/499 (61 ไฟล์) | `logs/c32-vitest-partAB.log` |
| backend ทั้งหมด | `<green-area-c17>\green-area-backend` | `$py -m pytest -q -rs -p no:cacheprovider` | `a87c28d` | ผ่าน 2,322 · ข้าม 81 · ล้ม 2 = ข้อ CRLF เดิม (`gee_utils.py`, `routers/lst.py`) · รอบนี้ไม่ได้แก้ backend | `logs/c32-backend-partAB.log` |
- เส้นตายพุธ 16 ธ.ค.: ข้อ 3 ผ่านก่อนเส้นตาย จึงไม่ได้ revert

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
- เทสต์ (ค) ที่เพิ่มใน `expectPlainThai` (GisWording.test.js): นอกกล่อง "รายละเอียดทางเทคนิค" ต้องไม่มี `/\(Local\)/i` และ `/Local\s+Sandbox/i`

| รอบ | cwd | HEAD | คำสั่ง | ผล | log |
|---|---|---|---|---|---|
| (ค) ก่อนแก้ | `<gis-w7-work>\wt-c752cfb\green-area-frontend` (คัดลอกเทสต์ใหม่เข้าไป) | `a87c28d` | `npx vitest run src/components/GisWording.test.js` | **ล้ม 5/7** (`home: "Local Sandbox" is visible` จากหัวหน้า, รายการประมวลผล, หาแผง GeoTIFF/ปุ่ม LDD ชื่อใหม่ไม่เจอ 3) | `logs/c32-local-tests-old.log` |
| (ค) หลังแก้ | `<green-area-c17>\green-area-frontend` | `97708f2` | คำสั่งเดียวกัน | ผ่าน 7/7 | `logs/c32-local-tests-new.log` |
| frontend ทั้งหมด | `<green-area-c17>\green-area-frontend` | `97708f2` | `npx vitest run` | ผ่าน 499/499 (61 ไฟล์) | `logs/c32-vitest-local.log` |
| backend ทั้งหมด | `<green-area-c17>\green-area-backend` | `97708f2` | `$py -m pytest -q -rs -p no:cacheprovider` | ผ่าน 2,322 · ข้าม 81 · ล้ม 2 = ข้อ CRLF เดิม · รอบนี้ไม่ได้แก้ backend | `logs/c32-backend-local.log` |

### ส่วน B: ภาพหลังแก้ที่ `97708f2` บน T0 ในเครื่อง
- รายละเอียด การเทียบก่อน/หลัง และเลย์เอาต์ที่ดูผิดปกติ 7 ข้อ: `c32-after-notes.md`
- `screens/c32-after-1-home.png` `fb97fde3…cf9b5131a` · `c32-after-2-upload-form.png` `e43a4265…aec8340b2a` · `c32-after-3-failed-report.png` `c5971c26…cb4267844` · `c32-after-4-activate.png` `c9c0c959…f8cb570b2d` (เต็มใน `screens/sha256.txt`)
- ต้องต่ออายุ token ของ gateway ใน T0 ก่อน (หมดอายุ 15 ธ.ค. 21:16) · ผู้ใช้อนุมัติในแชต 16 ธ.ค. · ไม่แตะฐานข้อมูล (`logs/c32-t0-key-renew.log`)
- ลองอาการ C27-2 ข้อ 2 แบบหน่วงเน็ตระหว่างเปิด T0 (00:37–00:42 · ไม่ถึง 20 นาที) · ผลอยู่ใน `<gis-w7-work>\c27-2\c27-2-summary.md`
- รายงานตอนปิดเดโม: ledger/profiles เดิม/ตาราง public เดิมไม่เปลี่ยนทั้งสองฐาน · source ไม่เปลี่ยน · `owned_workers_removed: true` · `cleanup_errors: []` · `docker ps -a` ไม่มี worker ใหม่ค้าง
- `gis-unlock` ในเครื่องย้ายไป `97708f2` ชั่วคราว แล้วคืนเป็น `44b7f82` (2026-12-16 00:46) · rev-parse = ls-remote = `44b7f82` · commit ที่ยังไม่ push บน `07_11-chayakorn-c25`: 14 (`logs/c32-gis-unlock.log`)
- ข้อมูลที่เพิ่มบน T0 รอบนี้ (ฐาน postgres): บัญชีทดสอบชุดใหม่ของเดโม · ชุดข้อมูลสังเคราะห์ 2 ชุด (กรุงเทพฯ 2021, 2020) · ฉบับร่าง 2 ฉบับ (ส่วน w1 ของแต่ละชุด · ยังไม่ส่งตรวจ)

## รอบ 6 (16 ธ.ค. 2569): รายงานผลตรวจให้ผ่านข้อ 5 และภาพหลังแก้ใหม่

### ส่วน A: commit `a33612f` บน `07_11-chayakorn-c25` (ในเครื่อง · ยังไม่ push · ยังไม่ติด tag)
`fix(gis): keep raw report codes in the technical box and say what they mean` · 4 ไฟล์ +68/−10 (`GisManagement.js`, `styles/gis.css`, `GisManagement.test.js`, `GisWording.test.js`)

**สาเหตุที่ค่าดิบอยู่นอกกล่อง "รายละเอียดทางเทคนิค"**
- ใน `NativeReport` (GisManagement.js) commit `7c0dfb9` (รอบ 3) ครอบ `<details className="gis-technical">` ไว้รอบบรรทัดรหัสไฟล์อัปโหลดบรรทัดเดียว แล้วปิด `</details>` ทันทีในบรรทัดเดียวกัน
- บรรทัดที่พิมพ์ `statistics` (`feature_count` ฯลฯ จาก `1cc60b0b`) และ `warnings` (จาก `7660d708`) อยู่ถัดจาก `</details>` จึงเป็นลูกของ `div.gis-report` โดยตรง ไม่ได้อยู่ในกล่อง
- กล่องจึง**ไม่ได้ว่าง**: มีรหัสไฟล์อัปโหลดอยู่ 1 บรรทัด แต่ตอนพับไว้ไม่เห็นอะไร · บันทึกรอบ 5 ใน `c32-after-notes.md` ที่ว่า "กล่องที่พับไว้ไม่มีเนื้อหา" ผิด เพราะตอนนั้นตรวจด้วย `innerText` ของ `<details>` ที่พับอยู่ ซึ่งได้แค่หัวกล่อง (แก้ในบันทึกแล้ว)
- เทสต์ (ค) เดิมไม่จับ เพราะรายการคำต้องห้ามไม่มีชื่อคีย์ดิบหรือรหัสข้อสังเกต และ fixture ของรายงานที่ไม่ผ่านมี `warnings: []` กับ `checks: []`

**bullet ล้นกรอบ:** `styles/base.css` รีเซ็ต `padding: 0` ให้ทุก element ทำให้ `ul` ในรายงานไม่มีระยะซ้าย จุดหัวข้อ (อยู่นอกกล่องข้อความตามค่าเริ่มต้น) จึงไปอยู่นอกเส้นขอบซ้ายของ `.gis-report` · เพิ่ม `.gis-report ul { margin:4px 0 8px; padding-left:20px; }` ใน `gis.css`

**รหัสดิบ → ข้อความไทย** (ที่มา: `green-area-backend/gis_worker/ldd_provider.py` และ `docs/gis/ldd-field-policy.md`)

| รหัส | ข้อความที่แสดง | ที่มาของความหมาย |
|---|---|---|
| `source_hash_match` | ไฟล์ตรงกับต้นฉบับที่บันทึกไว้ตอนอัปโหลด | ldd_provider.py 423–426: SHA256 ของไฟล์ที่อ่านต้องเท่ากับ `manifest.sha256` (ไม่เท่า = `LDD_SHA256_MISMATCH`) แล้วจึงเพิ่มชื่อนี้ |
| `archive_safety` | ZIP ผ่านการตรวจความปลอดภัย (ขนาด จำนวนไฟล์ ชื่อไฟล์ ชนิดไฟล์ การเข้ารหัส และอัตราการบีบอัด) | 427–428 หลัง `guarded_zip()` ผ่าน · 167–206: ขนาด ZIP/ไฟล์ย่อย จำนวนไฟล์ ≤ 64 พาธไม่ปลอดภัย ชื่อซ้ำ symlink ไฟล์พิเศษ เข้ารหัส วิธีบีบอัด อัตราบีบอัด ≤ 100 ชนิดไฟล์ที่ห้าม |
| `components` | มีไฟล์ .shp .shx .dbf .prj ครบ และจำนวนแปลงในไฟล์ .shp .shx .dbf ตรงกัน | 429–431 หลัง `_components()` (241–242 ต้องมี 4 นามสกุล) และ `_record_count()` (247–268 จำนวน record ของ shp/shx/dbf ต้องตรงกัน) |
| `encoding` | อ่านตัวอักษรในตารางได้ครบตาม Encoding | 432–434 หลัง `_encoding()` |
| `crs` | ระบบพิกัดในไฟล์ .prj ตรงกับที่ระบุ | 460–464: CRS จาก .prj ต้องเป็น 32647/32648/4326 และเท่ากับ CRS ใน manifest |
| `dataset_association` | พบเส้นเขตของจังหวัดที่ชุดข้อมูลระบุ และตารางรหัสการใช้ที่ดินที่ใช้ตรวจถูกต้อง | 465–476: หาเส้นเขตของ `request.province` แหล่งเส้นเขตต้องรู้จัก และตารางรหัส v2 ต้องถูกต้อง |
| `attributes` | คอลัมน์ตรงกับรูปแบบตารางของไฟล์ที่อนุมัติ | 499–507: `policy.resolve_profile(schema)` ผ่าน |
| `geometry` | ไม่พบรูปแปลงที่ผิดพลาด | 625–627: เพิ่มเมื่อ `geometry_error_count` เป็น 0 และไม่มีปัญหาเกินเขต/ซ่อมเกินเกณฑ์ |
| `province_bounds` | แปลงอยู่ในเขตจังหวัดตามเกณฑ์ | 625–627 (เงื่อนไขเดียวกับ `geometry`) |
| `ldd_codes` | ไม่พบรหัสการใช้ที่ดินที่ระบบไม่รู้จัก | 628–629: เพิ่มเมื่อ `unknown_code_count` เป็น 0 |
| ชื่อการตรวจอื่น (เช่นของชุดทดสอบ) | การตรวจอื่นอีก N รายการ (ดูชื่อในรายละเอียดทางเทคนิค) | ไม่เดาความหมาย |
| `BOUNDARY_APPROXIMATE` | ข้อสังเกต: ตรวจเขตจังหวัดด้วยเส้นเขตโดยประมาณ ไม่ใช่เส้นเขตจากผู้ผลิตข้อมูล | 640–642: ใช้เมื่อแหล่งเส้นเขตไม่ใช่ `ldd-package` ("an approximate one (OCHA cod-ab simplified 25 m, or GADM in older assets)") · ldd-field-policy.md บรรทัด 80–82 |
| `BOUNDARY_FROM_DATA_PRODUCER` | ข้อสังเกต: ตรวจเขตจังหวัดด้วยเส้นเขตที่มากับข้อมูลของผู้ผลิตข้อมูล ซึ่งไม่ใช่แหล่งอิสระ | 642 (แหล่ง `ldd-package`) · ldd-field-policy.md 82 "The producer's outline is not an independent source" |
| `DATA_YEAR_METADATA_DECLARED` | ข้อสังเกต: ปีข้อมูลมาจากที่ระบุไว้ในชุดข้อมูล ระบบไม่ได้อ่านหรือตรวจปีจากไฟล์ | 643 ใส่ทุกรายงาน · 114: `data_year` ในรายงานคัดลอกจากคำขอ (ปีของชุดข้อมูล) ไม่มีโค้ดอ่านปีจากไฟล์ |
| `LDD_POLICY_V2` | ข้อสังเกต: ตรวจด้วยเกณฑ์ตรวจไฟล์ LDD รุ่นที่ 2 | 644: เครื่องหมายที่ `assess()` (ตัวตรวจ policy-v2) ใส่ · `docs/gis/w5-ldd-publication-design.md` 128: ใช้เลือกวิธีเตรียมข้อมูล v2 |
| `FIELD_PROFILE_<ID>` | ข้อสังเกต: จับคู่คอลัมน์ได้ตรงกับรูปแบบตารางของไฟล์ที่อนุมัติ | 645–646 · ldd-field-policy.md 41 (ชื่อรูปแบบเต็มยังอยู่ใน "รายละเอียดการตรวจ") |
| รหัสข้อสังเกตอื่นที่ไม่รู้จัก | ข้อสังเกต: ข้อสังเกตอื่น (ดูรหัสในรายละเอียดทางเทคนิค) | ไม่เดาความหมาย |

- ข้อสังเกตเดิม 8 รหัสที่มีข้อความไทยอยู่แล้ว (`GEOMETRY_REPAIRED` ฯลฯ) คงข้อความและจำนวนในวงเล็บเหมือนเดิม และยังใช้ตัดสิน "ผ่านพร้อมข้อสังเกต" · รหัสกลุ่มใหม่ข้างบนไม่ใช้ตัดสิน (เหมือนเดิม) และไม่แสดงจำนวน เพราะเป็นเครื่องหมายที่ใส่ครั้งเดียวต่อรายงาน (`count: 1` เสมอ)
- ในกล่องรายละเอียดทางเทคนิค: รหัสไฟล์อัปโหลด · "ขั้นตรวจที่ผ่าน (รหัส): …" · ค่าดิบ 6 ตัวขึ้นไป (`feature_count: 0` ฯลฯ ตามที่รายงานมี) · "รหัสข้อสังเกต: <รหัส> (<จำนวน>)" ทุกตัว
- นอกกล่องยังเห็น (ข้อ 8): ผล · จำแนกผล · บรรทัด "แปลงที่ผ่าน … ไม่ผ่าน …" · "รหัสผลตรวจ: ขาดไฟล์ .prj" · "ปัญหา: … (n)" · จังหวัด/ปี/CRS/Encoding

**อื่น ๆ ในส่วน A**
- "การเปิดใช้ / ถอน / ย้อนกลับฉบับถูกปิดไว้ใน Sandbox Gate …" → "…ถูกปิดไว้ในการตั้งค่าของเครื่องทดสอบ …" (ตามตารางคำ: Local Target → เครื่องทดสอบ)
- หัวหน้าต่างยืนยัน "เปิดใช้ฉบับใน Sandbox" / "ถอนฉบับใน Sandbox" → "เปิดใช้ฉบับ (ใช้ทดสอบในเครื่องเท่านั้น)" / "ถอนฉบับ (ใช้ทดสอบในเครื่องเท่านั้น)" · เป็นข้อความหัวหน้าต่างเท่านั้น ไม่ได้ส่งใน body
- ฟอร์มอัปโหลด LDD: ย้าย `<p>` คำอธิบายไฟล์ ZIP ไปไว้เหนือ `<details>` "กำหนด CRS และ Encoding เอง" ถ้อยคำเดิมทุกตัวอักษร
- ไม่ได้แตะ: placeholder ของเครื่องมือนักพัฒนา ("…Local Sandbox" แสดงเฉพาะเมื่อตั้ง `VITE_GIS_DEV_TOOLS`) · ข้อความ reason ใน body · "นโยบาย: ldd-policy-v2 · รูปแบบตารางของไฟล์: ldd-lu-text-v1" ในกล่อง "รายละเอียดการตรวจ" (ไม่ใช่กล่องเทคนิค แต่พับไว้ และใบงานรอบนี้ไม่ได้สั่ง)
- เทสต์ของหัวหน้า `GisManagement.test.js` บรรทัด 392: เปลี่ยนข้อความที่หาจาก `/Sandbox Gate/` เป็น `/ถูกปิดไว้ในการตั้งค่าของเครื่องทดสอบ/` ความเข้มเท่าเดิม

**เทสต์ที่เพิ่ม (GisWording.test.js)**
- `expectPlainThai` เพิ่ม: นอกกล่องเทคนิคต้องไม่มี `/Sandbox/i` (ทุกสถานะที่เทสต์ (ค) ตรวจ)
- เทสต์ใหม่ "C32-5 (c) a failed report keeps raw key names and warning codes inside the technical box only": รายงานแบบเดียวกับที่ worker เขียนให้ ZIP ไม่มี .prj (checks 2 ชื่อ · ค่าดิบ 6 ตัว · ข้อสังเกต 4 รหัส) → นอกกล่องต้องไม่มีชื่อคีย์/รหัสใดเลย · ในกล่องต้องมีทุกตัว · นอกกล่องต้องยังมีเหตุผล "ขาดไฟล์ .prj" บรรทัดจำนวนแปลง และข้อความไทยของ `source_hash_match` กับ `DATA_YEAR_METADATA_DECLARED`

| รอบ | cwd | HEAD | คำสั่ง | ผล | log |
|---|---|---|---|---|---|
| ก่อนแก้ | `<gis-w7-work>\wt-c752cfb\green-area-frontend` (คัดลอก GisWording.test.js ใหม่เข้าไป) | `97708f2` | `npx vitest run src/components/GisWording.test.js` | **ล้ม 3/8**: `dataset detail: "Sandbox" is visible` · `GeoTIFF dataset detail: "Sandbox" is visible` · `"feature_count" is outside the technical box` | `logs/c32-r6-tests-old.log` |
| หลังแก้ | `<green-area-c17>\green-area-frontend` | `97708f2` + แก้ในเครื่อง (= `a33612f`) | คำสั่งเดียวกัน | ผ่าน 8/8 | `logs/c32-r6-tests-new.log` |
| frontend ทั้งหมด | `<green-area-c17>\green-area-frontend` | เหมือนแถวบน | `npx vitest run` | ผ่าน 500/500 (61 ไฟล์) | `logs/c32-vitest-r6.log` |
| backend ทั้งหมด | `<green-area-c17>\green-area-backend` | เหมือนแถวบน | `$py -m pytest -q -rs -p no:cacheprovider` | ผ่าน 2,322 · ข้าม 81 · ล้ม 2 = ข้อ CRLF เดิม (`gee_utils.py`, `routers/lst.py`) · ไม่ได้แก้ backend | `logs/c32-backend-r6.log` |
- eslint ไฟล์ที่แก้: ไม่มี error

### ส่วน B: ภาพหลังแก้ใหม่ทั้ง 4 ภาพ (ถ่าย 22:04–22:06 จาก `a33612f`)
- gis-unlock ในเครื่องย้ายไป `a33612f` ชั่วคราว → proof-only ผ่าน (ledger_top 57 · ledger_source_match true) และ readiness ตรงทุกเงื่อนไข → เดโม (ผู้ใช้ตั้งรหัสผ่านและล็อกอินเอง) → viewport 760x900 · ข้อมูลและขั้นตอนเดียวกับรอบก่อน
- ตรวจข้อความในหน้าก่อนถ่ายทุกภาพ: ไม่พบอีเมล JWT/key · นอกกล่องเทคนิคไม่พบ "(Local)" "Sandbox" และชื่อคีย์/รหัสดิบ 12 แบบ
- SHA256: after-1 `fb97fde3…f9b5131a` (byte ตรงกับรอบ 5 เพราะหน้าแรกไม่เปลี่ยน) · after-2 `d98fecb2…8c2bca54` · after-3 `32bdef53…5c6fd883` · after-4 `1975ac97…ec8fe831c` · ค่าเต็มอยู่ใน `screens/sha256.txt` (ตรวจซ้ำกับไฟล์ตรงทั้ง 4) และ `c32-after-notes.md`
- ผู้ใช้กด Ctrl+C ปิดเดโม: ledger และ profile เดิมไม่เปลี่ยนทั้งสองฐาน · source_unchanged · owned_workers_removed · cleanup_errors ว่าง · `docker ps -a` ไม่มีคอนเทนเนอร์ใหม่
- คืน gis-unlock: rev-parse `44b7f82` · ls-remote `44b7f82` · กลับไปที่ `07_11-chayakorn-c25` HEAD `a33612f` working tree สะอาด · ยังไม่ push 15 commit (`logs/c32-gis-unlock.log`)

### ส่วน C: ไฟล์หลักฐานใน green-area-w5 (ยังไม่ commit)
- `c31/c31-sources-todo.md`: แก้เป็น "ลิงก์นี้ผู้ช่วยหาจากเว็บแล้วใส่ไว้ใน prompt ไม่ได้มาจากใบงาน"
- `c29/c29-method.md`: working tree เป็น CRLF ใน index เป็น LF (`git ls-files --eol` = `i/lf w/crlf`) · `git diff --stat` ได้ 33 บรรทัด · ตอน commit ต้องดู `git diff --cached --stat` อีกครั้งว่าได้ราว 33 ไม่ใช่ 309 · ไม่ได้แก้ core.autocrlf (ยังเป็น true)

### ข้อเสนอ (ยังไม่ทำ)
- แถบ 4 ขั้นยังไม่บอกว่าอยู่ขั้นไหน (ทุกขั้นสีเดียวกัน ไม่มี `aria-current`) · เสนอให้ไฮไลต์ขั้นปัจจุบันและใส่ `aria-current="step"`
- ป้ายขั้นที่ 2 ("อัปโหลดไฟล์ เดี่ยวหรือเป็นส่วนของชุด") ขึ้นบรรทัดใหม่ที่ความกว้าง 760 px · เสนอให้ย่อคำหรือปรับเลย์เอาต์ของแถบที่จอแคบ

## การตัดสินใจที่ใบงานไม่ได้เขียน
1. **เปิด Docker Desktop และเปิด container ของ T0**
   - เครื่องเพิ่งรีสตาร์ต Docker ไม่ได้เปิดอยู่ container ของ T0 จึงหยุด
   - เปิด Docker Desktop แล้วรัน `manage.py start` container หลัก 4 ตัวขึ้น healthy แต่คำสั่งจบด้วย `LOCAL_PROOF_REJECTED` เพราะด่านสุดท้ายของ `start` ตรวจว่ายังไม่มี gis schema (ด่านนี้ใช้กับ T0 ใหม่เท่านั้น ส่วน T0 นี้ลงถึง 057 แล้ว) · ไม่ได้แก้ข้อมูลใด (`logs/c32-t0-start.log`)
   - ยืนยันสถานะด้วย proof-only ของ `c27_demo.py` แทน
2. **ย้าย `gis-unlock` ในเครื่องชั่วคราว 2 รอบ แบบ C27**
   - เหตุผล: เดโมบังคับว่า HEAD ต้องเป็น `gis-unlock`
   - รอบภาพก่อนแก้ย้ายไป `bcc2915` และรอบภาพหลัง C32 ข้อ 1 ย้ายไป `579558c` · ไม่ได้ push
   - คืนเป็น `44b7f82` ทั้งสองรอบ (ล่าสุด 2026-12-14 22:00) · rev-parse = ls-remote = `44b7f82` (`logs/c32-gis-unlock.log`)
3. **ใช้ตัวครอบเดโม `c27_demo.py` เดิม** (นอก repo · เพดาน ledger 57 · ตรวจ SHA256 ของ 055–057) ไม่ได้แก้ไฟล์ใดใน repo
4. **บัญชีและรหัสผ่าน:** เดโมสร้างบัญชีทดสอบใหม่บน T0 ในเครื่องรอบละ 1 ชุด (`@example.invalid`) · ผู้ใช้พิมพ์รหัสผ่านและล็อกอินเอง ไม่มีการบันทึกหรือแสดงรหัสผ่าน
5. **worker ค้างหลังปิดเดโมรอบภาพหลัง C32 ข้อ 1**
   - รายงานตอนปิดขึ้น `owned_workers_removed: false` และ `OWNED_WORKER_STOP_FAILED` 2 ครั้ง
   - worker 2 ตัวที่เดโมรอบนั้นสร้าง (ตรวจเวลาสร้างและ label ว่าเป็นของรอบนี้) ยังรันอยู่ จึงสั่ง `docker stop` เฉพาะ 2 ตัวนี้ → Exited (0) เหมือน worker ของรอบก่อน ๆ · ไม่ได้ลบ container
   - รายงานตอนปิดยืนยันว่า ledger, profiles เดิม, ตาราง public เดิม ไม่เปลี่ยนทั้งสองฐาน และ source ไม่เปลี่ยน
6. **แก้เทสต์นอก 3 ไฟล์ของใบงาน (`tests/test_ldd_upload_api.py`)** เฉพาะหลังผู้ใช้อนุมัติในแชต และแยกเป็น commit ของตัวเอง (`579558c`)
7. **เพิ่มเทสต์ backend ที่ตรวจโค้ดรวมสองฝั่ง (`ca06516`)** ผู้ใช้สั่งในแชต (14 ธ.ค. 2569) · ใช้ helper เดิม `THAI`, `esri_utm`, `make_dbf` จาก `tests/test_gis_ldd_declare.py` และ `zip_bytes` ของไฟล์เดิม
   - เทสต์ส่ง `crs=auto` เอง เพราะค่าเริ่มต้นของ API ยังเป็น `EPSG:32647` (มีแค่ฟอร์มที่ส่ง `auto`) · ถ้าไม่ส่ง ระบบจะไม่อ่าน CRS จากไฟล์
   - encoding ใช้ค่าเริ่มต้น `auto` · เพราะ ZIP มี .cpg ระบบจึงคงเป็น `auto` ให้ worker อ่าน .cpg เอง (ตามที่ 8572b4c ออกแบบ) · กรณีไม่มี .cpg ไม่ได้อยู่ในเทสต์นี้
8. **ถ่ายภาพเพิ่ม 2b** เพื่อให้เห็นค่าในส่วนพับที่ปิดอยู่ในภาพ 2 · ไม่ได้แทนภาพใดใน 4 ภาพที่ใบงานกำหนด
9. **(ง) "การเทียบวิธี V1 กับ V2"** ไม่มีหน้าจอเทียบจริงในโค้ด จึงซ่อนข้อความ V1/V2 ของฉบับ schema 1 ซึ่งเป็นสิ่งเดียวที่พูดถึง V1 กับ V2 (เทสต์ของหัวหน้า "V1 metadata is preserved but not dispatched to V2 worker" อ้างข้อความนี้)
10. **ฟอร์มประมวลผลเมื่อปิด flag และ backend ยังไม่เปิด GEE** ไม่มีแหล่งข้อมูลให้เลือก จึงขึ้นหมายเหตุและกันการส่ง แทนที่จะส่งงานจำลองโดยผู้ใช้ไม่รู้ (เดิมค่าว่างของ mode กลายเป็น `offline_synthetic`) · เมื่อตั้ง flag การทำงานเหมือนเดิมทุกอย่าง
    - **ใบงานสองข้อขัดกัน:** การปิดปุ่มส่งนี้เป็นผลของการซ่อน (ก) ซึ่งขัดกับข้อที่ห้ามเปลี่ยนการทำงานของส่วนประมวลผล · ถ้าไม่กัน ฟอร์มที่ไม่มีตัวเลือกแหล่งข้อมูลจะส่งงานจำลองออกไปโดยผู้ใช้ไม่เห็นว่าเป็นข้อมูลจำลอง · จึงเลือกทางที่กันไม่ให้ส่งงานจำลองโดยไม่รู้ตัว (ทางที่ปลอดภัยกว่า) · เมื่อ backend เปิด GEE หรือเมื่อตั้ง flag ฟอร์มทำงานเหมือนเดิม
11. **งาน Offline Synthetic ที่มีอยู่แล้วยังแสดงในรายการ** ซ่อนแค่การสร้างงานใหม่ เพราะการซ่อนประวัติงานที่มีอยู่เปลี่ยนการทำงานของส่วนประมวลผล (เสนอไว้ในส่วนที่ควรซ่อนเพิ่ม)
12. **ส่วนประมวลผล NDVI/LST** รอบ 15 ธ.ค. แก้เฉพาะ Retry/Worker ซึ่งไม่พอ เพราะส่วนนี้ไม่ได้รับยกเว้นจากเทสต์ (ค) · รอบ 4 (15 ธ.ค.) แก้ถ้อยคำที่เหลือแล้ว (ดูหัวข้อรอบ 4) · ชื่อคีย์สถิติยังคงเดิม
13. **ตั้งชื่อกล่องเทคนิคทุกกล่องว่า "รายละเอียดทางเทคนิค"** (class `gis-technical`) รวมกล่องเดิม 8 แบบ เพื่อให้หาง่ายและให้เทสต์ (ค) ตัดออกได้ตรง
15. **ต่ออายุ token ของ gateway ใน T0 (รอบ 5)** ใบงานไม่ได้เขียน · หยุดถามผู้ใช้ก่อน แล้วทำหลังได้อนุมัติ · ใช้ secret เดิม รูปแบบและอายุเท่า `manage.py prepare` · แก้แค่ 2 บรรทัด key ใน `kong.yml` · รีสตาร์ตแค่ gateway · ไม่สำรอง `kong.yml` เดิมเพราะ token เดิมหมดอายุแล้วและห้ามคัดลอกโฟลเดอร์ runtime
16. **ลอง C27-2 ด้วยการหน่วงที่ `Response.prototype.json` ในหน้าเว็บ** browser pane ไม่มีตัวหน่วงเน็ตแบบ DevTools และ `gisClient.js` เก็บ `fetch` ไว้ตั้งแต่โหลดโมดูล การครอบ `window.fetch` จึงไม่มีผล · หน่วงเฉพาะ response จาก `127.0.0.1:55422` แล้วคืนค่าเดิมหลังลอง · ไม่ได้แก้โค้ดใน repo
17. **สร้างชุดสังเคราะห์ใหม่ 2 ชุดบน T0 เพื่อลอง C27-2** อาการเกิดตอนอัปโหลดส่วนแรกของชุดว่าง จึงต้องใช้ชุดที่ยังไม่มีส่วน · ใช้ปี 2021 และ 2020 (2022/2023 มีชุดอยู่แล้ว) · ไม่ส่งตรวจต่อ
14. **คงข้อความ GeoTIFF ว่า "ยังไม่ใช่ผลวิเคราะห์ และไม่เปลี่ยนข้อมูลที่ระบบใช้อยู่"** ในบรรทัดผลตรวจ เพราะเทสต์ของหัวหน้าตรวจว่ารายงานแยกผลตรวจไฟล์ออกจากผลวิเคราะห์ · ลบเฉพาะส่วน "ไม่เปิดใช้ ไม่ Publish" ตามข้อ 7

## ข้อจำกัด
- ข้อ 5–6 GeoTIFF: แก้ข้อความแล้ว 15 ธ.ค. แต่ชื่อคำสั่งที่ส่งเป็น `reason` และ `aria-label` คงเดิม · ปุ่ม "ตรวจไฟล์จริงและเปิด Preview GeoTIFF" คงชื่อเดิมเหมือนปุ่มของ LDD (ปุ่ม "เปิดใช้ GeoTIFF (Local)" เปลี่ยนแล้วในรอบ 5) · `PublishedGeoTiffPanel.js` ไม่ได้แก้
- ข้อ 3: ป้ายขั้น 4 อยู่ในแผงเปิดใช้ LDD เท่านั้น · แผงเปิดใช้ GeoTIFF และปุ่มเปิดใช้ใน Sandbox ไม่มีป้ายขั้น 4 (GeoTIFF เปิดใช้ฉบับร่างที่มีใบรับรอง ไม่ใช่ "ฉบับที่ตรวจผ่าน")
- คำว่า "Preview" ยังอยู่ในชื่อปุ่ม 2 ปุ่ม ขณะที่ข้อความอื่นใช้ "ตัวอย่าง" · ชื่อคีย์สถิติ (`mean:` ฯลฯ) และ "Sandbox Gate" ยังเป็นภาษาอังกฤษ ("Local Sandbox" เปลี่ยนแล้วในรอบ 5)
- ปุ่ม "ถอนและใช้ฉบับ <8 ตัวแรกของรหัส> แทน" ยังมีรหัสฉบับบางส่วน เพราะต้องใช้แยกว่าจะใช้ฉบับไหน · ปุ่ม "ตรวจไฟล์จริงและเปิด Preview" คงชื่อเดิมเพราะไม่อยู่ในตาราง ("เปิดใช้ LDD (Local)" เปลี่ยนแล้วในรอบ 5)
- ตารางไฟล์ที่ล้มในแผงชุดยังแสดงรหัสข้อผิดพลาดดิบ (เช่น `MISSING_COMPONENT_PRJ`) เหมือนเดิม เพื่อคงเหตุผลไว้ตามข้อ 8
- ทดสอบแค่ T0 ในเครื่องกับข้อมูลสังเคราะห์ ไม่ได้ทดสอบกับ LDD จริงหรือบน deployed
- ภาพหลัง C32 ข้อ 1 แสดงแค่ฟอร์ม ยังไม่มีภาพที่ส่งไฟล์ด้วย CRS `auto` แล้วระบบอ่านจาก .prj จริง เพราะจะต้องอัปโหลดฉบับใหม่เข้า T0 ซึ่งรอบนี้ไม่ได้สั่ง
- เทสต์ backend 81 ข้อรันบน Windows ไม่ได้ (ต้องใช้ Linux หรือ pinned runtime) · 2 ข้อ CRLF ผ่านเฉพาะบนสำเนา LF
- เทสต์ set_part ของเรา (`579558c`) ไม่ผ่านเส้นทาง CRS/encoding `auto` แล้ว อาศัยเทสต์ของหัวหน้าใน `tests/test_gis_ldd_declare.py` ครอบคลุมแทน

## ยังไม่ได้ตรวจ
- ข้อ 4–8 ยังไม่ได้ดูบนเว็บจริง (T0) · ตรวจแค่ใน vitest · ภาพหลังแก้ของข้อ 3 จะถ่ายที่ tag C32
- ประวัติฉบับ (ปุ่มประวัติ) และฟอร์มสร้างงานประมวลผลยังไม่อยู่ในเทสต์ (ค)
- ข้อ 3: ดูบนเว็บจริงแล้วที่ 760 px เท่านั้น (ภาพหลังแก้ · ข้อสังเกตใน `c32-after-notes.md`) · ยังไม่ได้ดูบนจอมือถือ
- เลย์เอาต์ที่ดูผิดปกติ 7 ข้อใน `c32-after-notes.md` ยังไม่ได้แก้ (ใบงานรอบ 5 สั่งให้จดไว้ก่อน)
- token ใหม่ของ T0 หมดอายุ 2026-12-23 00:30 · ถ้าใช้ T0 หลังวันนั้นต้องต่ออายุอีก
- ยังไม่ได้ลองอัปโหลด ZIP จริงผ่านเว็บด้วย CRS `auto` ทั้งไฟล์ที่มี .cpg และไม่มี .cpg รวมทั้งกรณี .prj อ่านไม่ได้ (ควรได้ 422 `GIS_LDD_CRS_UNDETECTED`)
- ยังไม่ได้ตรวจว่าการอ่าน .prj ทำงานกับชุดหลายไฟล์ (set_part) ทุกส่วนหรือไม่ · ผ่านแค่เทสต์หน่วย
- ยังไม่ได้รันเทสต์ `dev/gis_local`, native, T1 และ T2 หลัง cherry-pick (รอบนี้ใบงานสั่งแค่ vitest กับ backend)
- หลังคืน `gis-unlock` ยังไม่ได้รัน proof-only ซ้ำ (ได้ `WRONG_BRANCH` เพราะ proof ต้องรันบน gis-unlock) · สถานะ ledger ยืนยันจากรายงานตอนปิดเดโมเท่านั้น
- remote `main` เป็น `e158fce` ไม่ใช่ `2f96884` · ยังไม่ได้ดูว่ามีอะไรเปลี่ยนและกระทบงานนี้หรือไม่

## ไฟล์หลักฐาน (ใน `gis-w7-work\c32\` · ยังไม่ได้คัดลอกเข้า green-area-w5)
- `c32-summary.md` (ไฟล์นี้) · `c32-conflicts.md` · `c32-before-notes.md` · `c32-step1-notes.md`
- `c32-after-notes.md` · `screens/c32-after-1..4.png` · `renew_t0_keys.py` · `diag_ready.py` · `diag_exp.py` · `save_shot.py` · `logs/c32-t0-key-renew.log` · `logs/c32-t0-proof-after.log` · `logs/c32-local-tests-old.log` · `logs/c32-local-tests-new.log` · `logs/c32-vitest-local.log` · `logs/c32-backend-local.log`
- `screens/c32-before-1..4.png` · `screens/c32-step1-1..4.png` · `screens/c32-step1-2b-upload-form-manual-open.png` · `screens/sha256.txt`
- `logs/c32-cherry-pick.log` · `logs/c32-vitest.log` · `logs/c32-backend.log` · `logs/c32-backend-after-testfix.log` · `logs/c32-backend-crlf-rerun.log` · `logs/c32-gis-unlock.log` · `logs/c32-t0-start.log` · `logs/c32-t0-proof.log` · `logs/c32-testfix-msg.txt`
- พาธในเครื่องใน log ถูกแทนด้วย placeholder (`<home>`, `<green-area-c17>`, `<gis-w5-work>`, `<gis-w6-work>`, `<scratchpad>`, `pytest-of-<user>`) · อีเมลผู้เขียน commit ใน `c32-cherry-pick.log` ถูกตัดเป็น `<email omitted>`
